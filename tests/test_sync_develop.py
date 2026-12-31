"""Run the two sync jobs against a local bare Git remote."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


SYNC = Path(__file__).resolve().parents[1] / "tools/sync_develop.py"


class DevelopSyncTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Sync Test")
        self.git("config", "user.email", "sync@example.invalid")
        self.git("init", "--bare", "-q", "remote.git")
        self.git("remote", "add", "origin", str(self.root / "remote.git"))
        self.initial = self.commit("version", "1")
        self.git("push", "-q", "origin", "main")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, encoding="utf-8").strip()

    def commit(self, path, content):
        (self.root / path).write_text(content, encoding="utf-8")
        self.git("add", "--", path)
        self.git("commit", "-qm", f"Update {path}")
        return self.git("rev-parse", "HEAD")

    def remote_tip(self, branch="develop"):
        return self.git("ls-remote", "origin", f"refs/heads/{branch}").split()[0]

    def sync(self, *args, failure=None):
        # Each job checks out the recorded release SHA and sees fresh remote refs.
        self.git("fetch", "--quiet", "origin")
        self.git("switch", "-q", "--detach", "main")
        output = self.root / "outputs"
        output.write_text("", encoding="utf-8")
        env = dict(os.environ, RELEASE_BRANCH="main", GITHUB_OUTPUT=str(output))
        result = subprocess.run([sys.executable, str(SYNC), *args], cwd=self.root,
                                env=env, capture_output=True, encoding="utf-8")
        if failure:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(failure, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
        return dict(line.split("=", 1) for line in output.read_text(encoding="utf-8").splitlines())

    def test_create_fast_forward_and_skip_current_or_ahead(self):
        create = self.sync()
        self.assertNotIn("merge", create)
        self.sync("--publish", create["candidate"])
        self.assertEqual(self.remote_tip(), self.initial)
        self.assertEqual(self.sync(), {})
        self.git("switch", "-q", "main")
        stamped = self.commit("version", "2")
        self.git("push", "-q", "origin", "main")
        advance = self.sync()
        self.assertNotIn("merge", advance)
        self.sync("--publish", advance["candidate"])
        self.assertEqual(self.remote_tip(), stamped)
        feature = self.commit("feature", "next")
        self.git("push", "-q", "origin", "HEAD:refs/heads/develop")
        self.assertEqual(self.sync(), {})
        self.assertEqual(self.remote_tip(), feature)

    def diverge(self, path):
        self.git("switch", "-q", "-c", "develop")
        feature = self.commit(path, "next")
        self.git("switch", "-q", "main")
        stamped = self.commit("version", "2")
        self.git("push", "-q", "origin", "main", "develop")
        return feature, stamped

    def test_only_publish_checked_merge_with_both_parents(self):
        feature, stamped = self.diverge("feature")
        outputs = self.sync()
        self.assertEqual(outputs["merge"], "true")
        self.assertEqual(self.remote_tip(), feature)
        self.assertEqual(self.git("show", "HEAD:feature"), "next")
        self.assertEqual(self.git("show", "HEAD:version"), "2")
        checked = self.git("rev-parse", "HEAD^{tree}")
        self.sync("--publish", "different", failure="merge result changed")
        self.assertEqual(self.remote_tip(), feature)
        self.sync("--publish", outputs["candidate"])
        new = self.remote_tip()
        self.assertEqual(self.git("show", "-s", "--format=%P", new), f"{feature} {stamped}")
        self.assertEqual(self.git("rev-parse", new + "^{tree}"), checked)
        self.assertEqual(self.remote_tip("main"), stamped)
        self.assertEqual(self.sync(), {})

    def test_conflict_leaves_both_branches_intact(self):
        feature, stamped = self.diverge("version")
        self.assertEqual(self.sync(failure="conflicts in a PR. Files: version"), {})
        self.assertEqual(self.remote_tip(), feature)
        self.assertEqual(self.remote_tip("main"), stamped)

    def test_concurrent_develop_update_requires_new_checks(self):
        self.diverge("feature")
        checked = self.sync()["candidate"]
        self.git("switch", "-q", "develop")
        newer = self.commit("another", "new work")
        self.git("push", "-q", "origin", "develop")
        self.sync("--publish", checked, failure="merge result changed")
        self.assertEqual(self.remote_tip(), newer)

    def test_superseded_release_cannot_publish(self):
        checked = self.sync()["candidate"]
        self.commit("version", "later")
        self.git("push", "-q", "origin", "HEAD:refs/heads/main")
        self.assertEqual(self.sync("--publish", checked), {})
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/develop"), "")
