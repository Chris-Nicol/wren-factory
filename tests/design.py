#!/usr/bin/env python3
"""Tests for skills/orchestrate-factory/design.py, with GitHub stubbed."""
import argparse
import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "skills/orchestrate-factory"))
import blockers  # noqa: E402
import design  # noqa: E402

A, B = "owner/app", "owner/other"
OLD = {"p/README.md": "Rules\n", "p/tokens.json": '{\n"teal": "#111111"\n}\n', "p/components/Pill/preview.html": "<i>\n"}


class Hub:
    def __init__(self, items=None, private=True, broken=()):
        self.items, self.private, self.broken, self.sent = items or {}, private, broken, []

    def get(self, url):
        path, _, _ = url.partition("?")
        repo, rest = "/".join(path.split("/")[1:3]), path.split("/")[3:]
        if not rest:
            return {"private": self.private}
        return self.items.get(repo, []) if rest == ["issues"] else [{"name": "lane: feature"}]

    def send(self, method, path, body):
        if any(b in path for b in self.broken):
            raise RuntimeError("HTTP 502")
        self.sent.append((method, path, body))
        return {"number": 50}

    def opened(self):
        return {p.split("repos/")[1].rsplit("/issues", 1)[0]: b for m, p, b in self.sent if p.endswith("/issues")}


def item(n, body, state="open", user="Owner", **more):
    return {"number": n, "body": body, "state": state, "user": {"login": user}, **more}


class Design(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        self.conf(name="Skylight", url="https://example.com/master", version="", apps=[{"repo": A}, {"repo": B}])
        self.open("v1", OLD, Hub())

    def conf(self, **values):
        f = self.dir / "design.json"
        old = json.loads(f.read_text()) if f.exists() else {}
        f.write_text(json.dumps({**old, **values}))
        return {**old, **values}

    def go(self, command, version, files=None, hub=None, **more):
        down = self.dir / "down"
        down.mkdir(exist_ok=True)
        rows = []
        for i, (path, text) in enumerate((files or {}).items()):
            (down / f"blob-{version}-{i}").write_text(text)
            rows.append(f"{path} {hashlib.sha256(text.encode()).hexdigest()[:12]}")
        (self.dir / "m.txt").write_text("\n".join(rows))
        a = argparse.Namespace(command=command, dir=self.dir, version=version, manifest=self.dir / "m.txt",
                               downloads=more.pop("downloads", down), director="owner", dry_run=False, **more)
        hub = hub or Hub()
        return design.run(a, hub.get, hub.send)

    def open(self, version, files, hub, **more):
        return self.go("open", version, files, hub, **more)

    def recorded(self):
        return json.loads((self.dir / "design.json").read_text())["version"]

    def test_first_copy_opens_nothing(self):
        hub = Hub()
        self.assertEqual(self.recorded(), "v1")
        self.assertEqual((self.dir / "master/p/README.md").read_text(), "Rules\n")
        self.assertEqual(hub.sent, [])

    def test_check_waits_for_the_master_to_stand_still(self):
        self.assertIn("no change", self.go("check", "v1"))
        self.assertIn("Leave it", self.go("check", "v2"))
        self.assertIn("Leave it", self.go("check", "v3"))
        self.assertIn("settled", self.go("check", "v3"))
        self.assertIn("no change", self.go("check", "v1"))
        self.assertIn("Leave it", self.go("check", "v3"))

    def test_diff_names_what_to_download(self):
        new = {**OLD, "p/tokens.json": "x\n", "p/new.css": "y\n"}
        del new["p/README.md"]
        self.assertEqual(self.go("diff", "v2", new), "changed p/tokens.json\nadded p/new.css\nremoved p/README.md")

    def test_tweak_opens_and_starts_in_each_app(self):
        hub = Hub()
        out = self.open("v2", {**OLD, "p/tokens.json": '{\n"teal": "#222222"\n}\n'}, hub)
        self.assertEqual(set(hub.opened()), {A, B})
        self.assertIn("opened #50 and started it", out)
        body = hub.opened()[A]["body"]
        self.assertIn("\nDesign master: v2\n", body)
        self.assertNotIn("Depends on", body)
        self.assertEqual(hub.opened()[A]["labels"], ["stage: defining", "lane: fix"])
        self.assertEqual(hub.opened()[A]["title"], "Bring in the Skylight change: tokens")
        mine = [(m, p.split(A)[1], b) for m, p, b in hub.sent if A in p]
        self.assertEqual([p for _, p, _ in mine], ["/labels", "/issues", "/issues/50/comments",
                                                   "/issues/50/labels/stage:%20defining", "/issues/50/labels"])
        self.assertIn('-"teal": "#111111"\n+"teal": "#222222"', mine[2][2]["body"])
        self.assertEqual(mine[-1][2], {"labels": ["stage: ready"]})
        self.assertEqual(self.recorded(), "v2")
        self.assertIn("#222222", (self.dir / "master/p/tokens.json").read_text())

    def test_app_that_started_it_gets_no_issue(self):
        for state in ("open", "closed"):
            with self.subTest(state):
                hub = Hub({A: [item(9, "Teal\n\nDesign master: v2\n", state)]})
                raised = design.raise_issue({"repo": A}, self.conf(), "v2", [], True, "owner", hub.get, hub.send)
                self.assertEqual((raised, hub.sent), (f"{A}: has it already, #9", []))

    def test_a_strangers_line_is_ignored(self):
        hub = Hub({A: [item(9, "Design master: v2", user="stranger")]})
        self.open("v2", {**OLD, "p/README.md": "New\n"}, hub)
        self.assertIn(A, hub.opened())

    def test_queues_behind_open_design_work(self):
        self.conf(apps=[{"repo": A, "after": [3, 4]}])
        hub = Hub({A: [item(3, ""), item(4, "", "closed"), item(8, "Design master: v0"),
                       item(9, "Design master: v0", pull_request={})]})
        out = self.open("v2", {**OLD, "p/README.md": "New\n"}, hub)
        self.assertIn("queued behind #3, #8", out)
        self.assertNotIn("stage: ready", str(hub.sent))
        self.assertEqual(blockers.parse(hub.opened()[A]["body"], A), ([(A, 3, "next"), (A, 8, "next")], False))

    def test_more_than_a_tweak_is_defined_first(self):
        many = "".join(f"line {i}\n" for i in range(design.SMALL_LINES + 1))
        for files in ({**OLD, "p/components/New/README.md": "New\n"}, {**OLD, "p/README.md": many}):
            with self.subTest(list(files)):
                self.conf(apps=[{"repo": A, "after": [3]}])
                hub = Hub({A: [item(3, "")]})
                self.open("v" + str(len(str(files))), files, hub)
                self.assertIn("lane: feature", hub.opened()[A]["labels"])
                self.assertNotIn("stage: ready", str(hub.sent))
                # Nothing for the sweep to start by itself.
                self.assertEqual(blockers.parse(hub.opened()[A]["body"], A), ([], False))

    def test_a_long_file_is_named_not_cut(self):
        hub = Hub()
        self.open("v2", {**OLD, "p/README.md": "x" * design.COMMENT_CHARS}, hub)
        self.assertIn("`p/README.md` (too long to show", hub.opened()[A]["body"])
        self.assertIn("lane: feature", hub.opened()[A]["labels"])

    def test_a_failure_leaves_the_version_for_next_time(self):
        with self.assertRaisesRegex(RuntimeError, "other: FAILED"):
            self.open("v2", {**OLD, "p/README.md": "New\n"}, Hub(broken=[B]))
        self.assertEqual(self.recorded(), "v1")
        self.assertEqual((self.dir / "master/p/README.md").read_text(), "Rules\n")

    def test_half_an_issue_is_taken_back(self):
        hub = Hub(broken=["app/issues/50/comments"])
        with self.assertRaisesRegex(RuntimeError, "app: FAILED"):
            self.open("v2", {**OLD, "p/README.md": "New\n"}, hub)
        method, _, body = [s for s in hub.sent if A in s[1]][-1]
        self.assertEqual((method, body["state"]), ("PATCH", "closed"))
        self.assertNotIn("Design master", body["body"])

    def test_never_posts_to_a_public_repo(self):
        hub = Hub(private=False)
        with self.assertRaisesRegex(RuntimeError, "public"):
            self.open("v2", {**OLD, "p/README.md": "New\n"}, hub)
        self.assertEqual(hub.sent, [])

    def test_wrong_or_missing_file_stops_it(self):
        empty = self.dir / "empty"
        empty.mkdir()
        with self.assertRaisesRegex(ValueError, "p/README.md"):
            self.open("v2", {**OLD, "p/README.md": "New\n"}, Hub(), downloads=empty)
        for bad in ("p/README.md", "../x " + "a" * 12, ""):
            with self.assertRaises(ValueError):
                design.manifest(bad)

    def test_a_republish_with_no_change_is_only_recorded(self):
        hub = Hub()
        self.assertIn("Nothing to tell", self.open("v2", OLD, hub))
        self.assertEqual((hub.sent, self.recorded()), ([], "v2"))


if __name__ == "__main__":
    unittest.main()
