import contextlib
import io
import pathlib
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import merge_ready

SHARED = ["deploy/", "packages.lock"]
GO = [".go"]


class MergeReadyTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.folder.name)
        self.git("init", "-q", "-b", "main")
        self.write("packages.lock", "one 1.0.0\n")
        self.write("README.md", "one\ntwo\nthree\n")
        self.write("src/orders/orders.go", "package orders\n")
        self.write("src/mail/mail.go", "package mail\n")
        self.write("deploy/lib/stack.js", "one\n")
        self.commit("start")
        self.git("branch", "change")

    def tearDown(self):
        self.folder.cleanup()

    def git(self, *args):
        done = subprocess.run(
            ("git", "-C", str(self.repo), "-c", "user.name=spec", "-c", "user.email=spec@example.com", "-c", "commit.gpgsign=false") + args,
            check=True,
            capture_output=True,
            text=True,
        )
        return done.stdout.strip()

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def on(self, branch, name, text):
        self.git("switch", "-q", branch)
        self.write(name, text)
        self.commit(branch + " changes " + name)
        return self.git("rev-parse", "HEAD")

    def run_tool(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = merge_ready.main(["--repo", str(self.repo), "--base", "main", "--head", "change"] + list(args))
        return code, out.getvalue(), err.getvalue()

    def state(self, **options):
        return merge_ready.assess(self.repo, "main", "change", SHARED, **options)["state"]

    def test_a_branch_that_has_everything_of_its_base_is_level(self):
        self.on("change", "src/orders/orders.go", "package orders\n\nvar A = 1\n")
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "Level with main")

    def test_behind_with_nothing_in_common_needs_no_update(self):
        self.on("change", "src/orders/orders.go", "package orders\n\nvar A = 1\n")
        self.on("main", "src/mail/mail.go", "package mail\n\nvar B = 1\n")
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "Behind main by 1, nothing in common: no update needed")

    def test_two_files_of_the_same_package_need_a_round_and_not_the_builder(self):
        self.on("change", "src/orders/orders.go", "package orders\n\nvar A = 1\n")
        self.on("main", "src/orders/other.go", "package orders\n\nvar B = 1\n")
        code, out, _ = self.run_tool()
        self.assertEqual(code, merge_ready.NEEDS_ROUND)
        self.assertIn("changed on both sides: src/orders/", out)
        self.assertTrue(out.strip().endswith("Needs a round on its merge with main: both changed src/orders/"))

    def test_a_round_on_the_merge_stands_until_the_base_changes_the_same_area_again(self):
        self.on("change", "src/orders/orders.go", "package orders\n\nvar A = 1\n")
        seen = self.on("main", "src/orders/other.go", "package orders\n\nvar B = 1\n")
        code, out, _ = self.run_tool("--checked", seen)
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "Behind main by 1, checked on its merge with main at %s, nothing in common since" % seen[:7])
        self.on("main", "src/mail/mail.go", "package mail\n\nvar C = 1\n")
        self.assertEqual(self.state(checked=seen), "checked")
        self.on("main", "src/orders/third.go", "package orders\n\nvar D = 1\n")
        self.assertEqual(self.state(checked=seen), "needs round")

    def test_a_checked_commit_that_is_not_on_the_base_is_ignored(self):
        self.on("change", "src/orders/orders.go", "package orders\n\nvar A = 1\n")
        self.on("main", "src/orders/other.go", "package orders\n\nvar B = 1\n")
        elsewhere = self.git("rev-parse", "change")
        self.assertEqual(self.state(checked=elsewhere), "needs round")
        self.assertEqual(self.state(checked="0" * 40), "needs round")

    def test_a_checked_commit_older_than_the_fork_counts_from_the_fork(self):
        old = self.git("rev-parse", "main")
        self.on("main", "src/orders/before.go", "package orders\n\nvar Z = 1\n")
        self.git("branch", "-f", "change", "main")
        self.on("change", "src/orders/orders.go", "package orders\n\nvar A = 1\n")
        self.on("main", "src/mail/mail.go", "package mail\n\nvar B = 1\n")
        found = merge_ready.assess(self.repo, "main", "change", SHARED, checked=old)
        self.assertEqual(found["state"], "fresh")
        self.assertIsNone(found["checked"])

    def test_a_conflict_needs_the_base_merged_in_whatever_was_checked(self):
        self.on("change", "README.md", "one\ntwo\nthree\nfour from the change\n")
        seen = self.on("main", "README.md", "one\ntwo\nthree\nfour from main\n")
        code, out, _ = self.run_tool("--checked", seen)
        self.assertEqual(code, merge_ready.NEEDS_BASE)
        self.assertIn("conflict: README.md", out)
        self.assertTrue(out.strip().endswith("Needs main merged in: conflict in README.md"))

    def test_a_shared_folder_is_one_area_however_deep_the_files_are(self):
        self.on("change", "deploy/lib/stack.js", "one\ntwo\n")
        self.on("main", "deploy/test/count.js", "104\n")
        self.assertEqual(self.state(), "needs round")
        self.assertEqual(merge_ready.assess(self.repo, "main", "change", [])["state"], "fresh")

    def test_a_shared_file_on_one_side_only_needs_nothing(self):
        self.on("change", "packages.lock", "one 1.0.0\n\ntwo 1.0.0\n")
        self.on("main", "src/mail/mail.go", "package mail\n\nvar B = 1\n")
        self.assertEqual(self.state(), "fresh")

    def test_documents_that_git_can_merge_need_nothing(self):
        self.on("change", "README.md", "one\ntwo\nthree\nfour from the change\n")
        self.on("main", "docs/notes.md", "a note\n")
        self.assertEqual(self.state(), "fresh")

    def test_with_code_suffixes_only_those_files_make_an_area(self):
        self.on("change", "src/orders/requests.sh", "one\n")
        self.on("main", "src/orders/features.txt", "two\n")
        self.assertEqual(self.state(), "needs round")
        self.assertEqual(self.state(code=GO), "fresh")
        self.on("main", "src/orders/other.go", "package orders\n")
        self.assertEqual(self.state(code=GO), "fresh")
        self.on("change", "src/orders/orders.go", "package orders\n\nvar A = 1\n")
        self.assertEqual(merge_ready.assess(self.repo, "main", "change", SHARED, code=GO)["common"], ["src/orders/"])

    def test_a_rule_changed_on_the_base_asks_every_branch_for_a_round(self):
        self.on("change", "src/orders/orders.go", "package orders\n\nvar A = 1\n")
        seen = self.on("main", "lint/rules.yml", "strict\n")
        code, out, _ = self.run_tool("--rules", "lint/")
        self.assertEqual(code, merge_ready.NEEDS_ROUND)
        self.assertTrue(out.strip().endswith("Needs a round on its merge with main: the rules changed (lint/)"))
        self.assertEqual(self.state(rules=["lint/"], checked=seen), "checked")

    def test_a_branch_that_changes_a_rule_needs_a_round_after_every_merge(self):
        self.on("change", "lint/rules.yml", "strict\n")
        self.assertEqual(self.state(rules=["lint/"]), "level")
        seen = self.on("main", "src/mail/mail.go", "package mail\n\nvar B = 1\n")
        self.assertEqual(self.state(rules=["lint/"]), "needs round")
        self.assertEqual(self.state(), "fresh")
        self.assertEqual(self.state(rules=["lint/"], checked=seen), "checked")
        self.on("main", "docs/notes.md", "a note\n")
        self.assertEqual(self.state(rules=["lint/"], checked=seen), "needs round")

    def test_a_file_at_the_top_is_an_area_of_its_own(self):
        self.on("change", "Makefile", "check:\n")
        self.on("main", "Dockerfile", "FROM scratch\n")
        self.assertEqual(merge_ready.assess(self.repo, "main", "change", [])["common"], ["the top folder"])

    def test_every_description_fits_a_commit_status(self):
        many = ["pkg/%02d/" % n for n in range(40)]
        for found in (
            {"state": "needs round", "behind": 3, "conflicts": [], "rules": [], "common": many, "checked": None},
            {"state": "needs round", "behind": 3, "conflicts": [], "rules": many, "common": [], "checked": None},
            {"state": "needs base", "behind": 3, "conflicts": many, "rules": [], "common": [], "checked": None},
        ):
            text = merge_ready.describe(found, "main")
            self.assertLessEqual(len(text), 140)
            self.assertIn("more", text)

    def test_an_unknown_commit_is_an_error_and_not_an_answer(self):
        code, out, err = self.run_tool("--head", "no-such-branch")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("no-such-branch", err)

if __name__ == "__main__":
    unittest.main()
