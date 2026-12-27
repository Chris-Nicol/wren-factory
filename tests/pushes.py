#!/usr/bin/env python3
"""Tests for the sweep's push alarm, with GitHub stubbed."""
import datetime as dt
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).parent.parent
sys.path[:0] = [str(ROOT / "skills/orchestrate-factory")]
import pushes  # noqa: E402

APP = "owner/app"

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

    def test_a_merge_into_main_before_next_existed_is_quiet(self):
        late = [event("branch_creation", "Owner", "2026-01-10T10:00:00Z")]
        self.assertEqual(self.strays([event("pr_merge", "Owner")], next=late), [])
        self.assertEqual(len(self.strays([event("pr_merge", "Owner", "2026-01-10T10:30:00Z")], next=late)), 1)

    def test_how_far_back(self):
        self.assertEqual(self.strays([event("push", "Owner", "2026-01-08T11:00:00Z")]), [])
        self.assertEqual(pushes.since("2026-01-10T11:00:00Z", NOW), NOW - dt.timedelta(hours=48))
        self.assertEqual(pushes.since("2026-01-05T11:00:00Z", NOW).day, 5)
        with self.assertRaises(RuntimeError):
            self.strays([event("push", "Owner")] * 100)


if __name__ == "__main__":
    unittest.main()
