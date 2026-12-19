"""Exercise the release CLI in disposable Git repositories, with no GitHub connection."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import release
import nexus_release


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("docs", "sdk", "src", "tools", "demos"):
            shutil.copytree(release.ROOT / name, self.root / name, ignore=shutil.ignore_patterns("__pycache__"))
        for name in (".gitattributes", ".gitignore", "project.json", "README.md", "CHANGELOG.md", "LICENSE"):
            shutil.copyfile(release.ROOT / name, self.root / name)
        self.git("init", "-q")
        self.git("config", "user.name", "Release Test")
        self.git("config", "user.email", "release@example.invalid")
        self.commit("feat: ship the host and its private SDK")
        config = self.read("project.json")
        self.host, self.sdk = config["hostVersion"], config["clientVersion"]
        self.assertIsNone(json.loads(self.cli("plan")))
        self.prepare("--bootstrap")
        self.cli("package", "--record")
        self.tag(self.host, self.sdk)
        self.original = self.root / "dist" / f"CaretakerKit-SDK-{self.sdk}.zip"
        self.saved = self.root / "dist/initial-sdk.zip"
        shutil.copyfile(self.original, self.saved)

    def command(self, *args, ok=True, env=None):
        variables = os.environ.copy()
        variables.pop("GITHUB_OUTPUT", None)
        variables.update(env or {})
        result = subprocess.run(args, cwd=self.root, capture_output=True, encoding="utf-8", env=variables)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result.stdout if ok else result.stderr

    def git(self, *args):
        return self.command("git", *args).strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "--allow-empty", "-qm", message)

    def cli(self, *args, **kwargs):
        return self.command(sys.executable, "tools/release.py", *args, **kwargs)

    def prepare(self, *args):
        return json.loads(self.cli("prepare", "--repository", "example/kit", *args))

    def read(self, path):
        return json.loads((self.root / path).read_text(encoding="utf-8"))

    def tag(self, host, sdk=None):
        self.commit("chore(release): v" + host)
        self.git("tag", "v" + host)
        if sdk:
            self.git("tag", "sdk-v" + sdk)

    def append(self, path, text):
        with (self.root / path).open("a", encoding="utf-8", newline="\n") as file:
            file.write(text + "\n")

    def test_host_and_sdk_releases_and_offline_retry(self):
        self.append("docs/developers/quick-start.md", "Queued author example.")
        self.commit("docs(sdk): document the queued example")
        self.assertIsNone(json.loads(self.cli("plan")))
        self.commit("fix(menu): restore selection")
        host_patch = release.next_version(self.host, release.PATCH)
        first = self.prepare()
        self.assertEqual((first["host"], first["sdk"], first["sdk_changed"]), (host_patch, self.sdk, False))
        self.cli("package", "--record", "--sdk-archive", str(self.saved))
        self.assertEqual(self.original.read_bytes(), self.saved.read_bytes())
        self.tag(host_patch)
        self.cli("package", "--sdk-archive", str(self.saved))
        with self.saved.open("ab") as file:
            file.write(b"corruption")
        self.assertIn("originating release", self.cli("package", "--sdk-archive", str(self.saved), ok=False))
        with ZipFile(self.original) as old:
            self.assertNotIn(b"Queued author example.", old.read("docs/developers/quick-start.md"))

        self.append("sdk/CaretakerKitIni.lua", "-- SDK release fixture")
        self.commit("fix(sdk): accept an empty INI value")
        second = self.prepare()
        sdk_patch = release.next_version(self.sdk, release.PATCH)
        self.assertEqual((second["host"], second["sdk"]), (release.next_version(host_patch, release.PATCH), sdk_patch))
        self.cli("package", "--record")
        self.tag(second["host"], sdk_patch)
        self.cli("package")
        self.assertIsNone(json.loads(self.cli("plan")))
        with ZipFile(self.root / "dist" / f"CaretakerKit-SDK-{sdk_patch}.zip") as new:
            self.assertIn(b"Queued author example.", new.read("docs/developers/quick-start.md"))
            self.assertIn(b"document the queued example", new.read("SDK/CHANGELOG.md"))
            self.assertIn(b"accept an empty INI value", new.read("SDK/CHANGELOG.md"))
            self.assertNotIn(b"restore selection", new.read("SDK/CHANGELOG.md"))
            self.assertIn(sdk_patch.encode(), new.read("SDK/CaretakerKitIni.lua").splitlines()[0])
        config = self.read("project.json")
        self.assertEqual(config["recommendedClient"], sdk_patch)
        self.assertTrue(config["sdkUrl"].endswith(f"/v{second['host']}/CaretakerKit-SDK-{sdk_patch}.zip"))

    def test_changelogs_from_bootstrap_through_a_documentation_only_push(self):
        host_log = self.root / "CHANGELOG.md"
        sdk_log = self.root / "sdk/CHANGELOG.md"
        for path in (host_log, sdk_log):
            self.assertIn("- ship the host and its private SDK", path.read_text(encoding="utf-8"))

        self.commit("docs: explain the pause menu")
        self.commit("docs(sdk): explain setting defaults")
        self.assertIsNone(json.loads(self.cli("plan")))
        self.cli("changelog")
        self.assertIn("## Unreleased\n\n- explain the pause menu", host_log.read_text(encoding="utf-8"))
        sdk_pending = sdk_log.read_text(encoding="utf-8")
        self.assertIn("## Unreleased\n\n- explain setting defaults", sdk_pending)
        self.commit("chore(release): update changelogs")
        self.cli("changelog")
        self.assertEqual(self.git("status", "--porcelain"), "")

        self.commit("fix(menu): restore the selected row")
        version = self.prepare()["host"]
        host_notes = host_log.read_text(encoding="utf-8")
        self.assertIn(f"## {version}\n\n- explain the pause menu\n- restore the selected row", host_notes)
        self.assertNotIn("## Unreleased", host_notes)
        self.assertNotIn("update changelogs", host_notes)
        self.assertEqual(sdk_log.read_text(encoding="utf-8"), sdk_pending)
        self.assertEqual(host_notes.count("ship the host and its private SDK"), 1)

    def test_release_gameplay_notes_are_version_specific(self):
        config = self.read("project.json")
        config["gameplayTests"] = [{"hostVersion": self.host, "gameVersion": "Update 7", "steamBuild": 27024100,
                                    "ue4ssCommit": "527a483b", "date": "2026-12-01"}]
        self.assertIn("Tested in game on The Last Caretaker Update 7", "\n".join(release.game_compatibility_notes(config, self.host)))
        self.assertIn("no successful test recorded", "\n".join(release.game_compatibility_notes(config, release.next_version(self.host, release.PATCH))))
        self.commit("ci(release): synchronize Nexus changelogs")
        self.assertIsNone(json.loads(self.cli("plan")))

    def test_pull_request_and_push_require_sdk_classification(self):
        self.append("sdk/CaretakerKitClient.lua", "-- Unclassified fixture")
        self.commit("fix(menu): update the wrong component")
        base = "v" + self.host
        error = self.cli("check-pr", base, "HEAD", env={"PR_TITLE": "docs(sdk): explain a field"}, ok=False)
        self.assertIn("release-bearing (sdk)", error)
        self.cli("check-pr", base, "HEAD", env={"PR_TITLE": "fix(sdk): correct the field"})
        self.assertIn("release-bearing (sdk)", self.cli("plan", ok=False))

    def test_highest_bump_and_breaking_migration(self):
        self.commit("fix(menu): open a panel")
        self.commit("fix(sdk): handle a default")
        self.commit("feat(sdk)!: replace the old method\n\nBREAKING CHANGE: Use register instead of add.\n"
                    "Move the handler to its last argument.\nHost-Change: minor")
        plan = self.prepare()
        self.assertEqual(plan["host"], release.next_version(self.host, release.MINOR))
        self.assertEqual(plan["sdk"], release.next_version(self.sdk, release.MAJOR))
        notes = (self.root / "sdk/CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("Use register instead of add. Move the handler to its last argument.", notes)
        self.assertNotIn("Host-Change:", notes)
        with self.assertRaisesRegex(ValueError, "migration"):
            release.classify("feat(sdk)!: remove the old method")

    def test_publish_resumes_verified_assets_without_overwriting(self):
        self.commit("fix(menu): restore a player setting")
        host = self.prepare()["host"]
        self.cli("package", "--record", "--sdk-archive", str(self.saved))
        self.tag(host)
        # Keep the release and its assets in memory. Only Git reads hit the temporary repo.
        assets = {}
        info = None
        writes = []
        fail_upload = True
        def remote(*args):
            nonlocal info, fail_upload
            if args[0] == "git":
                return self.git(*args[1:])
            self.assertEqual(args[:2], ("gh", "release"))
            action = args[2]
            if action == "create":
                info = {"isDraft": True}
            elif action == "upload":
                path = Path(args[4])
                if assets and fail_upload:
                    fail_upload = False
                    raise RuntimeError("interrupted")
                self.assertNotIn(path.name, assets)
                assets[path.name] = path.read_bytes()
            elif action == "download":
                (Path(args[-1]) / args[5]).write_bytes(assets[args[5]])
                return ""
            elif action == "edit":
                info["isDraft"] = False
            else:
                self.fail(args)
            writes.append(action)
            return ""

        def view(tag):
            if info is None:
                return None
            return dict(info, assets=[dict(name=k, state="uploaded", size=len(v)) for k, v in assets.items()])

        with ExitStack() as mocks:
            for name, value in (("ROOT", self.root), ("DIST", self.root / "dist"), ("run", remote), ("release_info", view)):
                mocks.enter_context(patch.object(release, name, value))
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                release.publish()
            self.assertTrue(info["isDraft"])
            release.publish()
            release.publish()
            self.assertEqual(writes, ["create", "upload", "upload", "edit"])
            self.assertEqual(set(assets), {f"CaretakerKit-{host}-player.zip", self.original.name})
            self.assertEqual(assets[self.original.name], self.saved.read_bytes())
            assets[self.original.name] = b"wrong bytes"
            with self.assertRaisesRegex(ValueError, "Published asset differs"):
                release.publish()
            self.assertEqual(writes.count("upload"), 2)

    def test_nexus_selects_only_the_verified_player_zip(self):
        tag = "v" + self.host
        name = f"CaretakerKit-{self.host}-player.zip"
        dist = self.root / "dist"
        expected_call = ("gh", "release", "download", tag, "--pattern", name, "--dir", str(dist), "--clobber")
        def fetch(*args):
            if args[0] == "git":
                return self.git(*args[1:])
            self.assertEqual(args, expected_call)

        with patch.object(nexus_release, "DIST", dist), patch.object(nexus_release, "run", fetch):
            self.assertEqual(nexus_release.download_player(tag), dist / name)
            (dist / name).write_bytes(self.saved.read_bytes())
            with self.assertRaisesRegex(ValueError, "checksum"):
                nexus_release.download_player(tag)


class NexusMainFileTest(unittest.TestCase):
    def test_tagged_changelog_includes_recovered_pre_release_checks(self):
        config = {"hostVersion": "1.0.0", "testTarget": {"steamBuild": 27024100, "ue4ssCommit": "527a483b"}}
        with patch.object(nexus_release, "run", side_effect=[json.dumps(config), "## 1.0.0\n\n- Initial release"]), \
                patch.object(nexus_release, "manifest", return_value={"historicalPreReleaseChecks": {"1.0.0": "Pre-release check"}}):
            notes = nexus_release.tagged_notes("v1.0.0")
        self.assertIn("Initial release", notes)
        self.assertIn("Pre-release check", notes)
        self.assertIn("Targets The Last Caretaker Update 7 (Steam BuildID 27024100); UE4SS revision 527a483b.", notes)

    def test_new_version_retry_wrong_target_and_downgrade(self):
        versions = [{"category": "main", "version": "1.0.0"}]
        data = {"mods/10/files": {"mod_files": [{"id": 20}]}, "mod-files/20/versions": {"versions": versions}}
        with patch.object(nexus_release, "nexus_data", side_effect=data.__getitem__):
            self.assertFalse(nexus_release.needs_upload("1.0.0", "10", "20"))
            self.assertTrue(nexus_release.needs_upload("1.0.1", "10", "20"))
            with self.assertRaisesRegex(ValueError, "does not belong"):
                nexus_release.needs_upload("1.0.1", "10", "21")
            versions.append({"category": "main", "version": "1.10.0"})
            with self.assertRaisesRegex(ValueError, "newer"):
                nexus_release.needs_upload("1.2.0", "10", "20")

    def test_existing_changelog_is_completed_and_retry_does_not_duplicate(self):
        saved = {"Preserve this existing note"}
        expected = ["Preserve this existing note", "Targets Update 7", "In-game testing pending"]
        with patch.object(nexus_release, "tagged_notes", return_value=expected), \
                patch.object(nexus_release, "existing_notes", side_effect=lambda *_: saved.copy()), \
                patch.object(nexus_release, "nexus_request") as request:
            def append(path, payload):
                self.assertEqual(path, "mods/10/changelogs")
                self.assertEqual(payload["version"], "1.0.0")
                saved.update(payload["changelog"].splitlines())
            request.side_effect = append
            nexus_release.sync_changelog("v1.0.0", "10")
            nexus_release.sync_changelog("v1.0.0", "10")
            request.assert_called_once()
        self.assertEqual(saved, set(expected))

    def test_backfill_includes_archived_versions_without_uploading(self):
        versions = [{"version": "1.0.0", "category": "archived"}, {"version": "1.1.0", "category": "main"}]
        with patch.object(nexus_release, "run", return_value="v1.0.0\nv1.1.0"), \
                patch.object(nexus_release, "file_versions", return_value=versions), \
                patch.object(nexus_release, "sync_changelog") as sync, \
                patch.object(nexus_release, "download_player") as download:
            nexus_release.backfill_changelogs("10", "20")
            self.assertEqual([call.args for call in sync.call_args_list], [("v1.0.0", "10"), ("v1.1.0", "10")])
            download.assert_not_called()
