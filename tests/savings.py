#!/usr/bin/env python3
"""Tests for skills/orchestrate-factory/savings.py and apps.py. All figures are made up."""
import datetime as dt
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "skills/orchestrate-factory"))
import apps  # noqa: E402
import health  # noqa: E402
import savings  # noqa: E402

NOW = dt.datetime(2026, 3, 20, 12, 0, tzinfo=dt.timezone.utc)
APP = "owner/app"


def run(*jobs, at="2026-03-19T10:00:00Z", workflow="CI", sha="a", conclusion="success", issue=None, event="pull_request"):
    jobs = [[1, *j] for j in jobs]
    return {"at": at, "workflow": workflow, "event": event, "sha": sha, "conclusion": conclusion, "issue": issue,
            "jobs": jobs, "minutes": sum(savings.billed(j[3]) for j in jobs)}


def ledger(*runs, releases=()):
    return {"runs": {f"{APP}#{i}": r for i, r in enumerate(runs)}, "issues": {f"{APP}#5": {"title": "A thing"}},
            "releases": {APP: [{"at": at, "credits": c} for at, c in releases]}}


def found(detail, health_doc=None):
    return {a["key"]: a for a in savings.advice(detail, health_doc or {}, NOW)}


class Merge(unittest.TestCase):
    CI = [("lint", 0, 20), ("test", 2, 70), ("db", 1, 25), ("smoke", 90, 50), ("gate / gate", 0, 10)]

    def test_short_jobs_side_by_side_are_worth_joining(self):
        a = found(ledger(run(*self.CI), run(*self.CI, sha="b")))[f"merge:{APP}:CI"]
        # 1 + 2 + 1 minutes against 115 seconds as one. Smoke waits on others and the gate is the kit's.
        self.assertEqual((a["saves"], a["of"]), (4, 12))
        self.assertIn("db, lint and test start", a["why"])

    def test_long_jobs_stay_apart(self):
        self.assertEqual(found(ledger(run(("a", 0, 600), ("b", 0, 610)))), {})

    def test_a_job_that_is_gone_is_not_advised_on(self):
        old = [run(("a", 0, 5), ("b", 0, 5), at="2026-03-10T10:00:00Z")]
        new = [run(("checks", 0, 10), at=f"2026-03-19T1{i}:00:00Z") for i in range(10)]
        self.assertEqual(found(ledger(*old, *new)), {})

    def test_reruns_are_not_joined_to_the_first_try(self):
        r = run(("a", 0, 5))
        r["jobs"].append([2, "b", 900, 5])
        self.assertEqual(found(ledger(r)), {})

    def test_old_runs_and_runs_without_jobs(self):
        r = run(*self.CI)
        del r["jobs"]
        self.assertEqual(found(ledger(r, run(*self.CI, at="2026-02-01T10:00:00Z"))), {})


class Others(unittest.TestCase):
    def test_a_quick_check_before_the_real_job(self):
        a = found(ledger(run(("build / check", 0, 8), ("build / build", 12, 100), workflow="Build")))["kit-jobs"]
        self.assertEqual((a["saves"], a["repo"]), (1, None))

    def test_a_dropped_run_counts_only_when_its_commit_was_checked_again(self):
        first = run(("a", 0, 100), conclusion="cancelled")
        again = run(("a", 0, 100), at="2026-03-19T10:05:00Z")
        self.assertEqual(found(ledger(first, again))["repeats"]["saves"], 2)
        self.assertEqual(found(ledger(first, {**again, "sha": "b"})), {})

    def test_releases_beyond_the_first_of_a_day(self):
        d = ledger(releases=[("2026-03-18T09:00:00Z", 15), ("2026-03-18T10:00:00Z", 15), ("2026-03-18T11:00:00Z", 0),
                             ("2026-03-19T09:00:00Z", 15), ("2026-01-01T09:00:00Z", 15), ("2026-01-01T10:00:00Z", 15)])
        a = found(d)[f"releases:{APP}"]
        self.assertEqual((a["saves"], a["of"], a["who"]), (15, 45, "director"))

    def test_a_long_thread_is_last_and_kept_apart_from_the_bill(self):
        h = {"costs": [{"at": "2026-03-16T22:00:00Z", "context": 100000, "sweep": 0.1},
                       {"at": "2026-03-19T22:00:00Z", "context": 300000, "sweep": 0.3}],
             "wakes": [{"at": "2026-03-19T10:00:00Z", "acted": False}] * 10 + [{"at": "2026-03-19T10:00:00Z", "acted": True}]}
        a = savings.advice(ledger(run(*Merge.CI)), h, NOW)
        self.assertEqual((a[-1]["key"], a[-1]["saves"], a[-1]["of"]), ("thread-length", 2.0, None))
        h["costs"][1]["sweep"] = 0.15
        self.assertNotIn("thread-length", found({}, h))

    def test_small_savings_are_left_out(self):
        big = [run(("a", 0, 6000), sha=str(i)) for i in range(3)]
        self.assertEqual(found(ledger(run(*Merge.CI), *big)), {})

    def test_what_the_director_decided(self):
        key, d = f"merge:{APP}:CI", ledger(run(*Merge.CI))
        self.assertEqual(found(d, {"advice": {key: {"state": "drafted", "url": "https://x.test"}}})[key]["state"], "drafted")
        for state in ("declined", "done"):
            self.assertNotIn(key, found(d, {"advice": {key: {"state": state}}}))


class Limits(unittest.TestCase):
    COSTS = {"allowance": {"actions_minutes": 100, "netlify_credits": 100, "netlify_reset_day": 31},
             "since": {"actions_minutes": "2026-03-01", "netlify_credits": "2026-02-28"},
             "used": {"actions_minutes": 150, "netlify_credits": 65}}

    def test_over_a_limit_and_on_course_to_run_out(self):
        o = savings.outlook(ledger(releases=[("2026-03-19T09:00:00Z", 35)]), self.COSTS, NOW)
        self.assertEqual(o["actions_minutes"]["over_usd"], 0.3)
        self.assertEqual((o["actions_minutes"]["resets"], o["netlify_credits"]["resets"]), ("2026-04-01", "2026-03-31"))
        self.assertEqual(o["netlify_credits"]["runs_out"], "2026-03-27")

    def test_a_limit_that_lasts(self):
        self.assertIsNone(savings.outlook(ledger(releases=[("2026-03-19T09:00:00Z", 15)]), self.COSTS, NOW)["netlify_credits"]["runs_out"])
        self.assertEqual(savings.outlook({}, {}, NOW), {})

    def test_december_rolls_into_january(self):
        self.assertEqual(savings.next_reset(dt.date(2026, 12, 13), 13), dt.date(2027, 1, 13))


class Page(unittest.TestCase):
    def test_one_apps_figures(self):
        d = ledger(run(("a", 0, 70), issue=5), run(("a", 0, 10), issue=5, at="2026-03-10T10:00:00Z"),
                   releases=[("2026-03-19T09:00:00Z", 15)])
        d["runs"]["owner/other#1"] = run(("a", 0, 600))
        m = {"issues": {f"{APP}#5": {"shipped_at": "2026-03-18T10:00:00Z", "builds": [{"at": "2026-03-18T09:00:00Z", "result": "failed"}],
                                     "hours": {"defining": 40, "building": 1, "answering": None, "review": 2, "release": 3}}}}
        s = {"costs": {"by_repo": {APP: {"minutes": 3, "credits": 15}}}, "roadmaps": {APP: {"url": "https://r.test"}}}
        p = apps.page(APP, "My app", d, m, s, {"app_usage": {APP: {"rows": []}}}, NOW)
        self.assertEqual((p["name"], p["roadmap"], p["released_at"]), ("My app", "https://r.test", "2026-03-19T09:00:00Z"))
        self.assertEqual([w["minutes"] for w in p["costs"]["weeks"]], [0, 0, 1, 2])
        self.assertEqual([(i["title"], i["minutes"]) for i in p["costs"]["dearest"]], [("A thing", 3)])
        self.assertEqual((p["crew"]["shipped"], p["crew"]["ready_to_live_hours"], p["crew"]["failed"]), (1, 6, 1))

    def test_an_app_with_nothing_recorded(self):
        p = apps.page("owner/new-app", "", {}, {}, {}, {}, NOW)
        self.assertEqual((p["name"], p["costs"], p["crew"], p["usage"]), ("New app", None, None, None))

    def test_usage_keeps_counts_and_labels_only(self):
        u = health.usage_doc({"rows": [{"label": "Opened", "now": 3, "before": 1, "text": "private"}], "alert": False}, NOW)
        self.assertEqual(u["rows"], [{"label": "Opened", "now": 3, "before": 1}])

    def test_no_ledger_means_no_savings_section(self):
        self.assertIsNone(health.saving_rows({}, {}, {}, NOW, str))
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(health.beside(f"{d}/state.json", "costs.json"), {})


if __name__ == "__main__":
    unittest.main()
