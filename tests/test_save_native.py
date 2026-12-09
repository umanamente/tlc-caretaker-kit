from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lupa.lua54 import LuaRuntime

from test_prototype import ROOT


NATIVE = ROOT / "src/CaretakerKit/Scripts/caretakerkit/save_native.lua"
STEAM_ID = "76561198000000001"
OTHER_ID = "76561198000000002"

# Reflected API doubles. Save files in these fixtures are read-only inputs.
GAME = r'''
local voyage, engine = "/Script/Voyage.", "/Script/Engine."
local function object(class, address)
    return {
        class = class,
        address = address,
        IsValid = function(self) return not self.invalid end,
        IsA = function(self, expected) return self.class == expected end,
        GetAddress = function(self) return self.address end,
        GetWorld = function(self) return self.world end,
    }
end
local function fstring(text)
    return { ToString = function() return text end }
end
world = object("/Script/Engine.World", 1)
controller = object(voyage.."VoyagePlayerController", 2)
hud = object(voyage.."VoyageHUD", 3)
state = object(voyage.."VoyagePlayerState", 4)
controller.world, hud.world, state.world, controller.PlayerState = world, world, world, state
function controller:IsLocalController() return not self.remote end
function controller:GetHUD() return hud end
function hud:GetOwningPlayerController() return self.owner or controller end
player = object(engine.."LocalPlayer", 5)
player.PlayerController, player.index = controller, 0
function player:GetSaveGamePlatformUserIdK2() return self.index end
instance = object(voyage.."VoyageGameInstance", 6)
function instance:IsPlaying() return self.playing == true end
function instance:GetPrimaryPlayer() return player end
subsystem = object(voyage.."VoyageGameStateSubsystem")
function subsystem:GetLastSaveTravelSlotName() return fstring(travelSlot or "") end
function subsystem:GetLastSaveSlotName() return fstring(manualSlot or "") end
function subsystem:GetLastAutoSaveSlotName() return fstring(autoSlot or "") end
function FindFirstOf(class)
    if class == "VoyageGameStateSubsystem" then return subsystem end
    assert(class == "VoyageGameInstance")
    return instance
end
local saves = object(voyage.."VoyageSaveGame")
function saves:GetSaveGameUserId(localPlayer)
    assert(localPlayer == player)
    return fstring(steamId)
end
function saves:GetSaveGameRootDirectory() return fstring(rootOverride or root) end
local hudLibrary = object(voyage.."VoyageBlueprintUIFunctionLibrary")
function hudLibrary:GetPersistentHudData(pc, key, out)
    assert(pc == controller and (key == "CaretakerKit.Settings" or key == "CaretakerKit.Profile"))
    if hudReadError then error("getter failed") end
    local value
    if key == "CaretakerKit.Profile" then value = profileHUD else value = hudValue end
    if value == nil then return false end
    out.bIsString, out.StringValue = not hudWrongType, fstring(value)
    return true
end
function hudLibrary:SetPersistentHudData(pc, key, data)
    assert(pc == controller and data.bIsString)
    hudWrites = (hudWrites or 0) + 1
    if refuseHUD then return false end
    if key == "CaretakerKit.Profile" then profileHUD = driftHUD or data.StringValue
    elseif key == "CaretakerKit.Settings" then hudValue = driftHUD or data.StringValue
    else error("Unexpected key") end
    if afterHUD then afterHUD() end
    return true
end
local guids = object(engine.."KismetGuidLibrary")
function guids:NewGuid() return nextGuid end
function guids:Conv_GuidToString(guid) return fstring(guid) end
local objects = {
    [voyage.."Default__VoyageSaveGame"] = saves,
    [voyage.."Default__VoyageBlueprintUIFunctionLibrary"] = hudLibrary,
    [engine.."Default__KismetGuidLibrary"] = guids,
}
function StaticFindObject(name) return objects[name] end
EFindName = { FNAME_Add = 1 }
function FName(name, mode)
    assert(mode == EFindName.FNAME_Add)
    return name
end
'''


class SaveNativeTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / f"CaretakerKit.{STEAM_ID}.profile.ck"
        self.backup = self.path.with_suffix(".ck.bak")
        self.staged = self.root / "local.ck.tmp"
        self.saves = self.root / "SaveGames" / STEAM_ID
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().root = self.saves.parent.as_posix()
        self.lua.globals().steamId = STEAM_ID
        self.lua.globals().otherId = OTHER_ID
        self.lua.execute(GAME)
        self.lua.globals().Native = self.lua.execute(NATIVE.read_text(encoding="utf-8"))
        self.lua.execute('native = Native.new(); context = assert(native:context())')

    def replace_local(self, expected):
        replace = self.lua.eval("function(path, staged, expected) return Native.replaceFile(path,staged,expected) end")
        return replace(self.path.as_posix(), self.staged.as_posix(), expected)

    def test_admits_current_account_and_checks_live_world_objects(self):
        self.assertEqual(self.lua.eval("context.localPrefix"), self.path.as_posix().removesuffix(".profile.ck"))
        self.assertIsNone(self.lua.eval("context.world"))
        self.lua.execute("instance.playing=true; original=native:context().world")
        self.assertTrue(self.lua.eval("original ~= nil"))
        for altered, restored in [
            ("controller.remote=true", "controller.remote=false"),
            ("hud.owner=state", "hud.owner=nil"),
            ("state.world=hud", "state.world=world"),
            ("hud.world=state", "hud.world=world"),
            ("hud.invalid=true", "hud.invalid=false"),
        ]:
            with self.subTest(altered=altered):
                self.lua.execute(altered)
                self.assertIsNone(self.lua.eval("native:context().world"))
                self.assertEqual(self.lua.eval("native:context().localPrefix"), self.path.as_posix().removesuffix(".profile.ck"))
                self.lua.execute(restored)
                self.assertEqual(self.lua.eval("native:context().world"), self.lua.eval("original"))
        self.lua.execute("hud.address=35")
        self.assertNotEqual(self.lua.eval("native:context().world"), self.lua.eval("original"))
        self.lua.execute("steamId=otherId")
        self.assertEqual(self.lua.eval("native:context().id"), OTHER_ID)

    def test_rejects_unknown_identity_and_invalid_save_root(self):
        for account in ("LocalSteamUser", "765123", "7656119800000000/", "765611980000000010"):
            with self.subTest(account=account):
                self.lua.globals().steamId = account
                self.assertIsNone(self.lua.eval("native:context()"))
        self.lua.globals().steamId = STEAM_ID
        for issue in ('rootOverride="SaveGames"', 'rootOverride=""', 'player.invalid=true'):
            with self.subTest(issue=issue):
                self.lua.execute(issue)
                self.assertIsNone(self.lua.eval("native:context()"))
                self.lua.execute("rootOverride,player.invalid=nil,nil")

    def test_local_replace_is_atomic_and_preserves_backup(self):
        self.staged.write_text("previous", encoding="utf-8")
        self.assertTrue(self.replace_local(""))
        self.assertEqual(self.path.read_bytes(), b"previous")
        self.staged.write_text("candidate", encoding="utf-8")
        self.assertTrue(self.replace_local("previous"))
        self.assertEqual(self.backup.read_bytes(), b"previous")
        self.assertEqual(self.path.read_bytes(), b"candidate")
        self.assertFalse(self.staged.exists())
        self.assertFalse(self.saves.parent.exists())

    def test_stale_local_write_does_not_replace_current_file(self):
        self.path.write_bytes(b"newer")
        self.backup.write_bytes(b"backup")
        self.staged.write_bytes(b"stale")
        self.assertEqual(self.replace_local("old"), (None, "settings_conflict"))
        self.assertEqual(self.path.read_bytes(), b"newer")
        self.assertEqual(self.backup.read_bytes(), b"backup")

    def test_rename_failure_restores_primary(self):
        self.path.write_bytes(b"before")
        self.staged.write_bytes(b"candidate")
        self.lua.execute("""
            local rename = os.rename
            os.rename = function(from, to)
                if from:find("local.ck.tmp", 1, true) then return nil, "fixture: publication failed" end
                return rename(from, to)
            end
        """)
        self.assertEqual(self.replace_local("before"), (None, "settings_write_failed"))
        self.assertEqual(self.path.read_bytes(), b"before")

    def test_checkpoint_uses_the_loaded_slot_and_changes_when_its_file_changes(self):
        self.prepare_world()
        self.saves.mkdir(parents=True)
        first = self.saves / f"{STEAM_ID}_0.sav"
        second = self.saves / f"{STEAM_ID}_1.sav"
        first.write_bytes(b"ordinary save")
        second.write_bytes(b"ordinary save")
        self.lua.execute('travelSlot=steamId.."/"..steamId.."_0"; manualSlot=steamId.."/"..steamId.."_1"')
        get = self.lua.eval("function() return native:checkpoint(context) end")
        anchor = get()
        self.assertEqual(len(anchor), 32)
        self.lua.execute("native = Native.new()")
        self.assertEqual(get(), anchor)
        self.assertNotEqual(self.lua.eval("native:checkpoint(context,true,false)"), anchor)
        first.write_bytes(b"changed stock save")
        self.assertNotEqual(get(), anchor)
        self.assertEqual(first.read_bytes(), b"changed stock save")

    def test_checkpoint_rejects_missing_foreign_and_custom_slots(self):
        self.prepare_world()
        for slot in ("", f"{OTHER_ID}/{OTHER_ID}_0", f"{STEAM_ID}/CaretakerKit.Profile",
                     f"{STEAM_ID}/{STEAM_ID}_../other", f"{STEAM_ID}/{STEAM_ID}_0"):
            with self.subTest(slot=slot):
                self.lua.globals().travelSlot = slot
                self.assertIsNone(self.lua.eval("native:checkpoint(context)"))
        self.assertFalse(self.saves.parent.exists())

    def test_profile_and_world_share_the_game_hud_with_distinct_keys(self):
        self.prepare_world()
        self.assertTrue(self.lua.eval('native:writeWorld(context,"","profile","profile")'))
        self.assertTrue(self.lua.eval('native:writeWorld(context,"","world","world")'))
        self.assertEqual(self.lua.eval('native:readWorld(context,"profile")'), "profile")
        self.assertEqual(self.lua.eval('native:readWorld(context,"world")'), "world")
        self.assertEqual(list(self.root.iterdir()), [])

    def prepare_world(self):
        self.lua.execute("instance.playing=true; context=assert(native:context())")
        self.assertTrue(self.lua.eval("context.world ~= nil"))

    def test_world_write_checks_expected_data_and_current_context(self):
        self.prepare_world()
        self.assertEqual(self.lua.eval("native:readWorld(context)"), "")
        self.assertTrue(self.lua.eval('native:writeWorld(context,"","雪")'))
        self.assertEqual(self.lua.eval("native:readWorld(context)"), "雪")
        self.assertEqual(self.lua.eval('native:writeWorld(context,"old","wrong")'), (None, "settings_conflict"))
        self.lua.execute("state.address=8")
        self.assertEqual(self.lua.eval('native:writeWorld(context,"雪","wrong")'), (None, "settings_conflict"))
        self.assertEqual(self.lua.eval("hudWrites"), 1)
        self.assertEqual(self.lua.eval("hudValue"), "雪")

    def test_world_errors_distinguish_preflight_from_unconfirmed_write(self):
        self.prepare_world()
        for invalid in ('"A\\0B"', 'string.char(255)', 'string.rep("x",32769)'):
            with self.subTest(invalid=invalid):
                result = self.lua.eval(f'native:writeWorld(context,"",{invalid})')
                self.assertEqual(result, (None, "settings_write_failed"))
                self.assertIsNone(self.lua.eval("hudWrites"))
        for arm, disarm in [
            ("refuseHUD=true", "refuseHUD=nil"),
            ('driftHUD="wrong readback"', "driftHUD=nil"),
            ("afterHUD=function() state.address=9 end", "afterHUD=nil; state.address=4"),
        ]:
            with self.subTest(arm=arm):
                self.lua.execute(arm)
                result = self.lua.eval('native:writeWorld(context,hudValue or "","candidate")')
                self.assertEqual(result, (None, "result_unknown"))
                self.lua.execute(disarm)
        self.assertEqual(self.lua.eval("hudWrites"), 3)
        for error in ('hudWrongType=true', 'hudReadError=true', 'hudValue=string.rep("x",32769)'):
            with self.subTest(error=error):
                self.lua.execute(error)
                self.assertEqual(self.lua.eval("native:readWorld(context)"), (None, "settings_read_failed"))
                self.lua.execute('hudWrongType,hudReadError,hudValue=nil,nil,"candidate"')

    def test_guid_normalization_rejects_zero_and_invalid_values(self):
        for invalid in ("00000000-0000-0000-0000-000000000000", "invalid", "g" * 32, "A" * 33):
            with self.subTest(invalid=invalid):
                self.lua.globals().nextGuid = invalid
                self.assertIsNone(self.lua.eval("native:guid()"))
        self.lua.globals().nextGuid = "01234567-89AB-CDEF-0123-456789ABCDEF"
        self.assertEqual(self.lua.eval("native:guid()"), "0123456789abcdef0123456789abcdef")
