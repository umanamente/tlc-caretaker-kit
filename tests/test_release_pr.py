"""Exercise release previews with real commits and a local GitHub API substitute."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import release_pr


class ReleasePreviewTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(patch.object(release_pr.release, "ROOT", self.root))
        self.enterContext(patch.object(release_pr, "os", environ={"GITHUB_REPOSITORY": "owner/kit"}))
        self.enterContext(patch.object(release_pr, "api", self.api))
        self.git("init", "-q", "-b", "develop")
        self.git("config", "user.name", "Preview")
        self.git("config", "user.email", "test@example.invalid")
        config = dict(hostVersion="1.7.0", clientVersion="1.4.0",
                      testTarget=dict(gameVersion="Update 8", steamBuild=123, ue4ssCommit="abcd"))
        (self.root / "project.json").write_text(json.dumps(config), encoding="utf-8")
        self.base = self.commit("chore: initial", "base")
        for tag in ("v1.7.0", "sdk-v1.4.0"):
            self.git("tag", tag)
        self.git("update-ref", "refs/remotes/origin/main", self.base)
        self.pulls, self.writes = [], []

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, encoding="utf-8").strip()

    def commit(self, message, text):
        (self.root / "file").write_text(text, encoding="utf-8")
        self.git("add", "project.json", "file")
        self.git("commit", "-qm", message)
        self.head = self.git("rev-parse", "HEAD")
        return self.head

    def api(self, path, method="GET", **fields):
        if method == "GET":
            if path == "pulls?state=open&base=main&head=owner:develop":
                return self.pulls
            sha = {"git/ref/heads/develop": self.head, "git/ref/heads/main": self.base}[path]
            return {"object": {"sha": sha}}
        self.writes.append((method, path))
        if method == "POST":
            self.assertEqual((path, fields.pop("head"), fields.pop("base")), ("pulls", "develop", "main"))
            self.pulls.append(dict(number=1, head={"repo": {"full_name": "owner/kit"}},
                                   user={"login": "github-actions[bot]"}, html_url="test", **fields))
        else:
            self.assertEqual((method, path), ("PATCH", "pulls/1"))
            self.pulls[-1].update(fields)
        return self.pulls[-1]

    def test_first_push_repeat_and_sdk_bump_preserve_notes(self):
        self.commit("docs: update guide", "docs")
        release_pr.main()
        item = self.pulls[0]
        self.assertIn("do not trigger", item["body"])
        item["body"] = "Manual notes\n" + item["body"] + "\nChecklist"
        release_pr.main()
        self.commit("feat(sdk): add colors\n\nHost-Change: minor", "sdk")
        self.git("commit", "--allow-empty", "-qm", "Merge pull request #12 from owner/colors")
        self.head = self.git("rev-parse", "HEAD")
        release_pr.main()
        release_pr.main()
        self.assertEqual(self.writes, [("POST", "pulls"), ("PATCH", "pulls/1")])
        self.assertIn("1.8.0 and SDK 1.5.0", item["title"])
        self.assertIn("add colors", item["body"])
        self.assertIn("#12", item["body"])
        self.assertTrue(item["body"].startswith("Manual notes\n"))
        self.assertTrue(item["body"].endswith("\nChecklist"))
        self.assertEqual(item["body"].count(release_pr.START), 1)

    def test_no_changes_revert_or_superseded_run(self):
        release_pr.main()
        self.commit("fix: edit", "edit")
        self.head = "a" * 40
        release_pr.main()
        self.commit("revert: undo", "base")
        release_pr.main()
        self.assertFalse(self.writes)

    def test_manual_pr_and_untrusted_text(self):
        self.pulls.append({"head": {"repo": {"full_name": "fork/kit"}}})
        self.commit("fix: ignore " + release_pr.END + " @someone", "changed")
        release_pr.main()
        item = self.pulls[-1]
        self.assertNotIn("@someone", item["body"])
        self.assertEqual(item["body"].count(release_pr.END), 1)
        item.update(user={"login": "owner"}, title="Release notes", body="Details")
        release_pr.main()
        self.assertEqual(item["title"], "Release notes")
        self.assertTrue(item["body"].startswith("Details\n\n"))
        self.assertIn("1.7.1", item["body"])
        item["body"] = release_pr.START + "manual text"
        with self.assertRaisesRegex(ValueError, "markers"):
            release_pr.main()

    def test_invalid_plan_still_opens_a_visible_pr(self):
        self.commit("feat(sdk)!: change API without migration", "sdk")
        release_pr.main()
        self.assertIn("plan is invalid", self.pulls[0]["body"])
