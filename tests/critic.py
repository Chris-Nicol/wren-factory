#!/usr/bin/env python3
"""Tests for skills/weekly-critic/critic.py, on a throwaway git repo."""
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).parent.parent / "skills/weekly-critic/critic.py"
spec = importlib.util.spec_from_file_location("critic_script", SCRIPT)
critic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(critic)

SAVE = "const save = () => {\n  post('/goals', goal);\n  clear();\n};\n"


class Repo:
    def __init__(self, root):
        self.root = root
        self.git("init", "-q", "-b", "next")

    def git(self, *args, when="2026-01-01T12:00:00Z"):
        env = {**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when, "GIT_CONFIG_GLOBAL": os.devnull,
               "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@example.com"}
        return subprocess.run(["git", "-C", self.root, *args], check=True, capture_output=True, text=True, env=env).stdout

    def commit(self, message, when, **files):
        for name, text in files.items():
            path = pathlib.Path(self.root, name.replace("__", "/") + ".ts" if "." not in name else name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message, when=when)


class CriticTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = os.path.join(cls.tmp.name, "app")
        os.mkdir(root)
        r = cls.repo = Repo(root)
        r.commit("Start (#1)", "2026-01-01T12:00:00Z", src__goals=SAVE, src__big="x\n" * 50)
        r.commit("Reading list (#2)", "2026-01-06T12:00:00Z", src__reading=SAVE.replace("goals", "reading"), src__big="x\n" * 60)
        r.git("checkout", "-q", "-b", "feat")
        r.commit("wip", "2026-01-07T12:00:00Z", src__big="x\n" * 80, src__late="const a = 1;\n")
        r.git("checkout", "-q", "next")
        r.git("merge", "-q", "--no-ff", "feat", "-m", "Merge pull request #3 from o/feat\n\nBigger thing", when="2026-01-08T12:00:00Z")
        r.commit("Tidy (#4)", "2026-01-09T12:00:00Z", src__big="x\n" * 81, **{"package-lock.json": "{}\n" * 900})
        r.commit("Patterns (#5)", "2026-01-20T12:00:00Z", **{"docs/patterns.md": "# Patterns\n\n## 1. A failed save says so\n\n## 2. One copy\n"})
        cls.root = r.root

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def item(self, **more):
        return {"key": "saves-fail-quietly", "cause": "silent-failure", "hat": "engineer", "title": "Some saves fail quietly",
                "detail": "What you typed is gone and nothing says so.", "rule": "patterns 1", "prs": [1, 2],
                "evidence": [{"path": "src/goals.ts", "line": 2, "quote": "post('/goals', goal);"},
                             {"path": "src/reading.ts", "line": 2, "quote": "post('/reading', goal);", "note": "same again"}], **more}

    def faults(self, *items, **kw):
        kw.setdefault("patterns", "docs/patterns.md")
        kw.setdefault("principles", "docs/principles.md")
        return critic.check(self.root, "next", {"items": list(items)}, **kw)

    def pack(self, **kw):
        return critic.pack(self.root, "next", until="2026-01-10T00:00:00Z", **kw)

    # pack
    def test_lists_the_weeks_prs_squashed_or_merged(self):
        got = self.pack()
        self.assertEqual([(m["pr"], m["title"]) for m in got["merged"]], [(4, "Tidy"), (3, "Bigger thing"), (2, "Reading list")])
        self.assertEqual(got["merged"][1]["added"], 21)

    def test_names_what_several_prs_touched_grew_and_is_new(self):
        got = self.pack()
        self.assertEqual(got["touched_most"], [{"path": "src/big.ts", "prs": [4, 3, 2]}])
        self.assertEqual(got["grew_most"], [{"path": "src/big.ts", "was": 50, "now": 81}])
        self.assertEqual(got["new_files"], ["src/late.ts", "src/reading.ts"])

    def test_leaves_out_lockfiles_and_skipped_paths(self):
        self.assertNotIn("package-lock.json", [f["path"] for f in self.pack()["largest"]])
        self.assertEqual(self.pack(skip=["^src/big"])["touched_most"], [])

    def test_an_empty_week(self):
        got = critic.pack(self.root, "next", until="2026-01-18T00:00:00Z")
        self.assertEqual((got["merged"], got["grew_most"], got["new_files"]), ([], [], []))

    def test_stops_on_a_shallow_clone(self):
        shallow = os.path.join(self.tmp.name, "shallow")
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{self.root}", shallow], check=True, capture_output=True)
        with self.assertRaisesRegex(critic.Stop, "shallow"):
            critic.pack(shallow, "HEAD")

    # check
    def test_a_sound_memo_passes_and_so_does_an_empty_one(self):
        self.assertEqual(self.faults(self.item()), [])
        self.assertEqual(self.faults(), [])

    def test_refuses(self):
        one = self.item()["evidence"][0]
        cases = {
            "isn't at src/goals.ts:2": {"evidence": [{**one, "quote": "never written here"}, self.item()["evidence"][1]]},
            "isn't in the code": {"evidence": [{**one, "path": "src/gone.ts"}, self.item()["evidence"][1]]},
            "too short": {"evidence": [{**one, "quote": "post"}, self.item()["evidence"][1]]},
            "one place only": {"evidence": [one, one]},
            "at least two merged PRs": {"prs": [1]},
            "#99 was never merged": {"prs": [1, 99]},
            "no rule patterns 9": {"rule": "patterns 9"},
            "principles isn't signed": {"rule": "principles 1"},
            "must read like": {"rule": "the first one"},
            "hat must be": {"hat": "designer"},
            "cause must be": {"cause": "Silent failure"},
            "title must be": {"title": "x" * 81},
            "detail must be": {"detail": ""},
        }
        for words, change in cases.items():
            with self.subTest(words):
                faults = self.faults(self.item(**change))
                self.assertEqual(len(faults), 1, faults)
                self.assertIn(words, faults[0])

    def test_refuses_a_fourth_item_and_a_repeated_key(self):
        faults = self.faults(*[self.item(key=f"k{n}") for n in range(4)])
        self.assertEqual(faults, ["4 items: at most 3"])
        self.assertIn("the same key twice", self.faults(self.item(), self.item())[0])

    def test_never_raises_a_finding_again(self):
        faults = self.faults(self.item(), past=[{"key": "saves-fail-quietly", "stage": "Dismissed"}, {"title": "No key"}])
        self.assertEqual(faults, ["saves-fail-quietly: already raised, and now Dismissed"])

    def test_a_quote_over_two_lines_and_a_line_out(self):
        ev = [{"path": "src/goals.ts", "line": 1, "quote": "post('/goals', goal);\n  clear();"}, self.item()["evidence"][1]]
        self.assertEqual(self.faults(self.item(evidence=ev)), [])

    # the command
    def test_check_writes_roadmap_items_only_when_sound(self):
        memo, out, past = (os.path.join(self.tmp.name, n) for n in ("memo.json", "out.json", "past.json"))
        args = ["check", "--repo", self.root, "--ref", "next", "--github", "o/app", "--patterns", "docs/patterns.md", "--memo", memo, "--past", past, "--out", out]
        pathlib.Path(past).write_text(json.dumps({"a": {"title": "Old"}}))
        pathlib.Path(memo).write_text(json.dumps({"items": [self.item(prs=[1])]}))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(critic.main(args), 1)
            self.assertFalse(os.path.exists(out))
            pathlib.Path(memo).write_text(json.dumps({"items": [self.item()]}))
            self.assertEqual(critic.main(args), 0)
        doc = json.loads(pathlib.Path(out).read_text())["critic-saves-fail-quietly"]
        sha = self.repo.git("rev-parse", "next").strip()
        self.assertEqual((doc["stage"], doc["source"], doc["cause"]), ("Suggested", "critic", "silent-failure"))
        self.assertEqual(doc["sources"][0], {"label": "src/goals.ts:2", "url": f"https://github.com/o/app/blob/{sha}/src/goals.ts#L2"})
        self.assertEqual(doc["sources"][-1]["url"], "https://github.com/o/app/pull/2")


if __name__ == "__main__":
    unittest.main()
