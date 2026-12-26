#!/usr/bin/env python3
"""Tests for protection/protect.py and the sweep's push alarm, with GitHub stubbed."""
import base64
import copy
import datetime as dt
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).parent.parent
sys.path[:0] = [str(ROOT / "protection"), str(ROOT / "skills/orchestrate-factory")]
import protect  # noqa: E402
import pushes  # noqa: E402

KIT, APP = "owner/kit", "owner/app"
RELEASE = """jobs:
  ship:
    uses: owner/kit/.github/workflows/release-ship.yml@v2.0.0
    permissions:
      contents: write
%s"""


class GitHub:
    """A fake GitHub that keeps rulesets and records every write."""

    def __init__(self, ran=("app", "gate / gate", "kit", "plugin-version"), factory="app: x\n",
                 release=RELEASE % "      statuses: write\n", ship="gh api repos/x/statuses/$HEAD", free=False):
        self.ran, self.free, self.rulesets, self.writes = ran, free, {}, []
        self.files = {"factory.yml": factory, "release.yml": release, "release-ship.yml": ship}

    def __call__(self, path, method="GET", body=None):
        path = path.partition("?")[0]
        if "/rulesets" in path:
            if self.free:
                raise protect.Refused("private repo on GitHub Free: rules need GitHub Pro")
            if method != "GET":
                self.writes.append((method, body["name"]))
                n = int(path.split("/")[-1]) if method == "PUT" else len(self.rulesets) + 1
                self.rulesets[n] = {**copy.deepcopy(body), "id": n}
                # GitHub fills in settings of its own.
                for r in self.rulesets[n]["rules"]:
                    if r["type"] == "pull_request":
                        r["parameters"]["allowed_merge_methods"] = ["merge", "squash", "rebase"]
                return self.rulesets[n]
            tail = path.split("/")[-1]
            return list(self.rulesets.values()) if tail == "rulesets" else copy.deepcopy(self.rulesets[int(tail)])
        if "/contents/" in path:
            text = self.files[path.split("/")[-1]]
            if text is None:
                raise protect.NotFound(path)
            return {"content": base64.b64encode(text.encode()).decode()}
        if path.endswith("/pulls"):
            return [{"number": 8, "merged_at": None, "head": {"sha": "b"}},
                    {"number": 7, "merged_at": "2026-01-01T00:00:00Z", "head": {"sha": "a"}}]
        if path.endswith("/check-runs"):
            return {"check_runs": [{"name": n, "app": {"id": protect.ACTIONS}} for n in self.ran]}
        raise AssertionError(path)


def go(github, kind="kit", repo=KIT, parts=None, apply=False):
    said = []
    code = protect.run(kind, repo, parts or list(protect.FILES[kind]), apply, github, said.append)
    return code, "\n".join(said)


class Protect(unittest.TestCase):
    def test_a_dry_run_writes_nothing(self):
        g = GitHub()
        code, said = go(g)
        self.assertEqual((code, g.writes), (1, []))
        self.assertIn("would create it: rules deletion, non_fast_forward, pull_request, required_status_checks; "
                      "checks kit, plugin-version", said)

    def test_apply_creates_then_finds_nothing_to_do(self):
        g = GitHub()
        self.assertEqual(go(g, apply=True)[0], 0)
        self.assertEqual(g.writes, [("POST", "wren: main"), ("POST", "wren: kit tags")])
        code, said = go(g, apply=True)
        self.assertEqual((code, len(g.writes)), (0, 2))
        self.assertEqual(said.count("OK "), 2)

    def test_drift_is_named_and_put_back_and_other_rulesets_are_left(self):
        g = GitHub()
        g.rulesets[1] = {"id": 1, "name": "someone else's"}
        go(g, apply=True)
        main = g.rulesets[2]
        main["enforcement"] = "disabled"
        main["bypass_actors"] = [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}]
        main["rules"] = [r for r in main["rules"] if r["type"] != "deletion"]
        code, said = go(g)
        self.assertEqual(code, 1)
        for part in ('enforcement is "disabled"', "the bypass list is", "rule deletion is missing", "would update"):
            self.assertIn(part, said)
        self.assertEqual(go(g, apply=True)[0], 0)
        self.assertEqual(g.writes[-1], ("PUT", "wren: main"))
        self.assertEqual(g.rulesets[1], {"id": 1, "name": "someone else's"})

    def test_a_hidden_bypass_list_is_never_ok(self):
        want = protect.wanted("kit", "tags", KIT, None)
        have = {k: v for k, v in want.items() if k != "bypass_actors"}
        self.assertIn("can't be read", protect.differences(want, have)[0])

    def test_free_private_repos_are_refused_plainly(self):
        code, said = go(GitHub(free=True), "app", APP, apply=True)
        self.assertEqual(code, 2)
        self.assertIn("rules need GitHub Pro", said)

    def test_a_check_that_never_ran_is_refused(self):
        g = GitHub(ran=("kit",))
        code, said = go(g, parts=["main"], apply=True)
        self.assertEqual((code, g.writes), (2, []))
        self.assertIn("plugin-version didn't run on PR 7", said)

    def test_an_app_names_its_own_checks(self):
        g = GitHub(ran=("app", "db", "gate / gate"), factory='protect:\n  checks: [app, db, "gate / gate"]\n')
        self.assertEqual(go(g, "app", APP, ["next"], True)[0], 0)
        self.assertEqual(protect.required(g.rulesets[1]), ["app", "db", "gate / gate"])

    def test_app_main_waits_for_a_release_that_can_get_through(self):
        for g, why in ((GitHub(release=RELEASE % ""), "needs `statuses: write`"),
                       (GitHub(ship="git push"), "kit v2.0.0 doesn't set the release status"),
                       (GitHub(release=None), "no release.yml on main"),
                       (GitHub(release="jobs:\n  a:\n    runs-on: x\n"), "doesn't call the kit's")):
            code, said = go(g, "app", APP, ["main"], True)
            self.assertEqual((code, g.writes), (2, []))
            self.assertIn(why, said)
        g = GitHub()
        self.assertEqual(go(g, "app", APP, ["main"], True)[0], 0)
        self.assertEqual(protect.required(g.rulesets[1]), ["release"])

    def test_release_sets_the_status_the_rule_asks_for(self):
        ship = (ROOT / ".github/workflows/release-ship.yml").read_text()
        self.assertIn("-f context=release ", ship)
        self.assertLess(ship.index("/statuses/$HEAD"), ship.index("git push origin"))
        rule = json.loads((ROOT / "protection/rules/app-main.json").read_text())
        self.assertEqual(protect.required(rule), ["release"])

    def test_no_rule_file_has_a_bypass(self):
        for f in (ROOT / "protection/rules").glob("*.json"):
            self.assertEqual(json.loads(f.read_text())["bypass_actors"], [], f.name)


NOW = dt.datetime(2026, 1, 10, 12, 0, tzinfo=dt.timezone.utc)
BOT = pushes.ACTIONS


def event(kind, who, at="2026-01-10T09:01:00Z", after="b" * 40):
    return {"id": 1, "activity_type": kind, "actor": {"login": who} if who else None, "timestamp": at,
            "before": "a" * 40, "after": after}


def dispatch(who="Owner", path=".github/workflows/release.yml", **kw):
    return {"triggering_actor": {"login": who}, "path": path, "status": "completed",
            "created_at": "2026-01-10T09:00:00Z", "updated_at": "2026-01-10T09:02:00Z", **kw}


MERGED = event("pr_merge", "Owner")


class Alarm(unittest.TestCase):
    def strays(self, main=(), next=(MERGED,), runs=()):
        def get(url):
            if "/actions/runs" in url:
                return {"workflow_runs": list(runs)}
            return list(main if "refs/heads/main" in url else next)
        return [line for _, line in pushes.stray(APP, "owner", pushes.since(None, NOW), get)]

    def test_merges_and_releases_are_quiet(self):
        self.assertEqual(self.strays(next=[MERGED, event("pr_merge", BOT), event("branch_creation", "Owner")]), [])
        self.assertEqual(self.strays([event("push", BOT)], runs=[dispatch()]), [])
        self.assertEqual(self.strays([event("push", BOT)], runs=[dispatch(status="in_progress",
                                                                        updated_at="2026-01-10T09:00:30Z")]), [])

    def test_a_push_by_the_directors_login_is_named(self):
        self.assertEqual(self.strays([event("push", "Owner")], runs=[dispatch()]),
                         ["app: Owner pushed straight to main at 2026-01-10T09:01:00Z "
                          "https://github.com/owner/app/compare/aaaaaaaaaaaa...bbbbbbbbbbbb"])

    def test_every_other_way_round_is_named(self):
        self.assertIn("pushed straight to next", self.strays(next=[event("push", BOT)])[0])
        self.assertIn("force-pushed next", self.strays(next=[event("force_push", "Owner")])[0])
        gone = self.strays(next=[event("branch_deletion", None, after=pushes.ZERO)])[0]
        self.assertIn("someone unknown deleted next", gone)
        self.assertIn("/commit/aaaa", gone)
        self.assertIn("merged a PR past Release into main", self.strays([event("pr_merge", "Owner")])[0])

    def test_a_bot_push_without_the_directors_release_is_named(self):
        for run in ([], [dispatch("stranger")], [dispatch(path=".github/workflows/build.yml")],
                    [dispatch(updated_at="2026-01-10T09:00:30Z")]):
            self.assertEqual(len(self.strays([event("push", BOT)], runs=run)), 1)

    def test_a_repo_with_no_next_ships_from_main(self):
        self.assertEqual(self.strays([event("pr_merge", "Owner")], next=[]), [])
        self.assertEqual(len(self.strays([event("push", "Owner")], next=[])), 1)

    def test_how_far_back(self):
        self.assertEqual(self.strays([event("push", "Owner", "2026-01-08T11:00:00Z")]), [])
        self.assertEqual(pushes.since("2026-01-10T11:00:00Z", NOW), NOW - dt.timedelta(hours=48))
        self.assertEqual(pushes.since("2026-01-05T11:00:00Z", NOW).day, 5)
        with self.assertRaises(RuntimeError):
            self.strays([event("push", "Owner")] * 100)


if __name__ == "__main__":
    unittest.main()
