#!/usr/bin/env python3
"""Tests for skills/orchestrate-factory/health.py, with GitHub stubbed."""
import base64
import datetime as dt
import importlib.util
import pathlib
import sys
import unittest

path = pathlib.Path(__file__).parent.parent / "skills/orchestrate-factory/health.py"
sys.path.insert(0, str(path.parent))
spec = importlib.util.spec_from_file_location("health", path)
health = importlib.util.module_from_spec(spec)
spec.loader.exec_module(health)

NOW = dt.datetime(2026, 1, 10, 12, 0, tzinfo=dt.timezone.utc)
REPO = "owner/app"


def issue(n, *labels, user="owner", pr=False):
    x = {"number": n, "title": f"Item {n}", "html_url": f"https://github.com/{REPO}/issues/{n}",
         "created_at": "2026-01-01T00:00:00Z", "user": {"login": user},
         "labels": [{"name": l} for l in labels]}
    if pr:
        x["pull_request"] = {}
    return x


def labelled(label, at):
    return {"event": "labeled", "label": {"name": label}, "created_at": at}


def run(rows, events=None, prs=None, checks=None, compare=None, runs=(), medium=False, review=None):
    def get(url):
        url = url.split("?")[0]
        if url.endswith("/issues"):
            return rows
        if url.endswith("/events"):
            return (events or {}).get(int(url.split("/")[-2]), [])
        if "/pulls/" in url:
            n = int(url.split("/")[-1])
            return {"user": {"login": "claude[bot]"}, "title": "PR", "body": "", "draft": False,
                    "head": {"sha": "s", "ref": "feat/x", "repo": {"full_name": REPO}},
                    **(prs or {}).get(n, {})}
        if "/check-runs" in url:
            return {"check_runs": checks if checks is not None else [check()]}
        if url.endswith("/comments"):
            return [{"user": {"login": who}, "body": body} for who, body in review or []]
        if url.endswith("/actions/runs"):
            return {"workflow_runs": list(runs)}
        if url.endswith("/factory.yml"):
            text = "needs_label: needs-owner  # the app's own\n"
            text += "gate:\n  self_merge: medium\n" if medium else "gate:\n  # self_merge: medium\n"
            if review is not None:
                text += "\nreview:\n  # how to run it\n  serve: npm run preview\n"
            return {"content": base64.b64encode(text.encode()).decode()}
        if "/compare/" in url:
            if compare is None:
                raise health.NotFound(url)
            return compare
        raise AssertionError(url)
    return health.repo_rows(REPO, "Owner", "needs-fallback", NOW, get)


def check(name="ci", id=1, conclusion="success", status="completed", at="2026-01-09T09:00:00Z"):
    return {"name": name, "id": id, "status": status, "conclusion": conclusion, "completed_at": at}


def ahead(*files):
    return {"ahead_by": 2, "files": [{"filename": f} for f in files],
            "commits": [{"commit": {"committer": {"date": d}}} for d in ("2026-01-08T00:00:00Z", "2026-01-09T00:00:00Z")]}


class Waiting(unittest.TestCase):
    def test_question_waits_from_the_last_time_the_label_was_added(self):
        _, waiting, _ = run([issue(1, "stage: building", "needs-owner")],
                            {1: [labelled("needs-owner", "2026-01-02T00:00:00Z"), labelled("needs-owner", "2026-01-05T00:00:00Z")]})
        self.assertEqual([(w["why"], w["since"], w["counts"]) for w in waiting],
                         [("Needs your answer", "2026-01-05T00:00:00Z", True)])

    def test_green_pr_waits_from_its_last_check(self):
        _, waiting, _ = run([issue(2, "size: big", pr=True)])
        self.assertEqual((waiting[0]["why"], waiting[0]["since"]), ("Sign off and merge", "2026-01-09T09:00:00Z"))

    def test_prs_that_do_not_wait_on_the_director(self):
        self.assertEqual(run([issue(2, "small", pr=True)])[1], [])
        self.assertEqual(run([issue(2, pr=True)], prs={2: {"draft": True}})[1], [])
        self.assertEqual(run([issue(2, pr=True)], prs={2: {"user": {"login": "stranger"}}})[1], [])
        self.assertEqual(run([issue(2, pr=True)], checks=[check(status="in_progress", conclusion=None, at=None)])[1], [])
        bump = {2: {"head": {"sha": "s", "ref": "chore/kit-v1.2.3", "repo": {"full_name": REPO}}}}
        self.assertEqual(run([issue(2, pr=True)], prs=bump)[1], [])

    def test_small_pr_that_changes_tests_waits(self):
        self.assertEqual(len(run([issue(2, "small", "tests changed", pr=True)])[1]), 1)

    def test_parent_in_review_waits_outside_the_cap(self):
        _, waiting, _ = run([issue(3, "roadmap", "stage: review")], {3: [labelled("stage: review", "2026-01-04T00:00:00Z")]})
        self.assertEqual((waiting[0]["since"], waiting[0]["counts"]), ("2026-01-04T00:00:00Z", False))

    def test_parent_with_an_open_pr_is_asked_once(self):
        rows = [issue(3, "roadmap", "stage: review"), issue(4, pr=True)]
        whys = lambda body: sorted(w["why"] for w in run(rows, prs={4: {"body": body}})[1])
        self.assertEqual(whys("Closes #3."), ["Ready to merge"])
        self.assertEqual(whys("See #3."), ["Ready to merge", "Yours to review and close"])

    def test_strangers_issues_are_left_out(self):
        row, waiting, _ = run([issue(4, "needs-owner", user="stranger")])
        self.assertEqual((row["queue"], waiting), ([], []))


class Stuck(unittest.TestCase):
    def test_red_pr_is_stuck_and_only_the_latest_run_of_a_check_counts(self):
        red = check(id=1, conclusion="failure")
        self.assertEqual(len(run([issue(2, pr=True)], checks=[red])[2]), 1)
        self.assertEqual(run([issue(2, pr=True)], checks=[red, check(id=2)])[2], [])

    def test_ready_without_a_pr_after_an_hour(self):
        ev = lambda at: {5: [labelled("stage: ready", at)]}
        self.assertEqual(len(run([issue(5, "stage: ready")], ev("2026-01-10T10:30:00Z"))[2]), 1)
        self.assertEqual(run([issue(5, "stage: ready")], ev("2026-01-10T11:30:00Z"))[2], [])
        self.assertEqual(run([issue(5, "stage: ready"), issue(6, "small", pr=True)], ev("2026-01-10T10:30:00Z"),
                             prs={6: {"body": "Closes #5"}}, checks=[check(at="2026-01-10T11:45:00Z")])[2], [])


    def test_a_pr_that_should_have_merged_itself(self):
        late = [check(at="2026-01-10T11:00:00Z")]
        just = [check(at="2026-01-10T11:45:00Z")]
        whys = lambda *labels, **kw: [[x["why"] for x in rows] for rows in run([issue(2, *labels, pr=True)], **kw)[1:]]
        self.assertEqual(whys("size: medium", checks=late, medium=True), [[], ["Green, but it hasn't merged itself"]])
        self.assertEqual(whys("size: medium", checks=just, medium=True), [[], []])
        self.assertEqual(whys("size: medium", checks=late), [["Ready to merge"], []])
        self.assertEqual(whys("size: big", checks=late, medium=True), [["Sign off and merge"], []])
        self.assertEqual(whys("size: medium", "settings changed", checks=late, medium=True), [["Ready to merge"], []])

    def test_a_question_holds_a_pr_that_would_merge_itself(self):
        late = [check(at="2026-01-10T11:00:00Z")]
        whys = lambda rows, **kw: [[(x["number"], x["why"]) for x in r] for r in run(rows, checks=late, **kw)[1:]]
        # On the PR itself: it waits for the answer, and is never called stuck.
        self.assertEqual(whys([issue(2, "small", "needs-owner", pr=True)]), [[(2, "Needs your answer")], []])
        # On the issue it closes, colon or not: the issue is the ask, the PR is neither stuck nor ready.
        for body in ("Closes #5", "Fixes: #5"):
            self.assertEqual(whys([issue(5, "stage: review", "needs-owner"), issue(2, "small", pr=True)],
                                  prs={2: {"body": body}}), [[(5, "Needs your answer")], []])
            self.assertEqual(whys([issue(5, "stage: review", "needs-owner"), issue(2, "size: medium", pr=True)],
                                  prs={2: {"body": body}}, medium=True), [[(5, "Needs your answer")], []])
        # A kit bump is held the same way.
        self.assertEqual(whys([issue(2, "needs-owner", pr=True)], prs={2: {"head": {
            "sha": "s", "ref": "chore/kit-v1.2.0", "repo": {"full_name": REPO}}}}), [[(2, "Needs your answer")], []])
        # With no question, the small one that hasn't merged is stuck, as before.
        self.assertEqual(whys([issue(5, "stage: review"), issue(2, "small", pr=True)], prs={2: {"body": "Closes #5"}}),
                         [[], [(2, "Green, but it hasn't merged itself")]])

    def test_the_question_label_comes_from_the_app(self):
        self.assertEqual(health.app_settings(REPO, lambda url: {"content": base64.b64encode(
            b"app: X\nneeds_label: 'needs-me'\n").decode()})[3], "needs-me")
        self.assertEqual(health.app_settings(REPO, lambda url: {"content": base64.b64encode(b"app: X\n").decode()})[3],
                         "needs-director")

    def test_a_pr_is_not_ready_until_the_reviewer_has_spoken(self):
        bot = "github-actions[bot]"
        said = lambda verdict, sha="s": [(bot, f"<!-- wren-review -->\n<!-- wren-review-verdict: {verdict} {sha} -->\n")]
        late, just = "2026-01-10T11:00:00Z", "2026-01-10T11:45:00Z"
        def whys(review, *labels, at=just, **kw):
            sha = {2: {"head": {"sha": "abc", "ref": "feat/x", "repo": {"full_name": REPO}}}}
            out = run([issue(2, *(labels or ["size: big"]), pr=True)], prs=sha, checks=[check(at=at)], review=review, **kw)
            return [[x["why"].split(":")[0] for x in rows] for rows in out[1:]]
        self.assertEqual(whys(said("ready", "abc")), [["Sign off and merge"], []])
        self.assertEqual(whys(said("fixed", "abc")), [["Sign off and merge"], []])
        # The review ended without a verdict: nobody should be offered the merge.
        self.assertEqual(whys([(bot, "<!-- wren-review -->\n**Review: didn't finish.**")]), [[], ["Nobody has reviewed it"]])
        # Still running, then never started, then only an older commit was reviewed.
        self.assertEqual(whys([]), [[], []])
        self.assertEqual(whys([], at=late), [[], ["Nobody has reviewed it"]])
        self.assertEqual(whys(said("ready", "0ff"), at=late), [[], ["Nobody has reviewed it"]])
        self.assertEqual(whys(said("asks", "abc")), [["Answer the reviewer's question on its issue"], []])
        # Anyone can write a comment. Only the workflow's counts.
        self.assertEqual(whys([("stranger", said("ready", "abc")[0][1])], at=late), [[], ["Nobody has reviewed it"]])
        # Small PRs skip the reviewer, and so does an app without one.
        self.assertEqual(whys([], "size: small", "tests changed"), [["Ready to merge"], []])
        self.assertEqual(whys(None), [["Sign off and merge"], []])

    def test_failed_runs_from_today_that_were_not_put_right(self):
        def go(*runs, stage="stage: ready"):
            return [x["title"] for x in run([issue(5, stage)], {5: [labelled(stage, "2026-01-10T11:30:00Z")]}, runs=runs)[2]]
        r = lambda id, name, conclusion, title="Item 5", at="2026-01-10T11:00:00Z": {
            "id": id, "name": name, "conclusion": conclusion, "status": "completed", "display_title": title,
            "updated_at": at, "html_url": "u"}
        self.assertEqual(go(r(1, "Build", "failure")), ["Build failed: Item 5"])
        self.assertEqual(go(r(1, "Build", "failure"), r(2, "Build", "success")), [])
        self.assertEqual(go(r(1, "Build", "failure"), r(2, "Build", "skipped")), ["Build failed: Item 5"])
        self.assertEqual(go(r(1, "Build", "failure"), stage="stage: review"), [])
        self.assertEqual(go(r(1, "Release", "failure", "x")), ["Release failed"])
        self.assertEqual(go(r(1, "Release", "failure", "x", "2026-01-08T11:00:00Z")), [])
        self.assertEqual(go(r(1, "Release (live)", "failure", "x")), ["Release (live) failed"])
        self.assertEqual(go(r(1, "Release (test)", "failure", "x")), [])


class Release(unittest.TestCase):
    def test_due_held_housekeeping_and_none(self):
        row, waiting, _ = run([], compare=ahead("src/a.ts", "README.md"))
        self.assertEqual((row["release"], waiting[0]["since"]), ("due", "2026-01-08T00:00:00Z"))
        self.assertEqual(run([issue(2, pr=True)], compare=ahead("src/a.ts"))[0]["release"], "held")
        row, waiting, _ = run([], compare=ahead(".github/workflows/ci.yml", "docs/specs/1.md"))
        self.assertEqual((row["release"], waiting), ("housekeeping", []))
        self.assertEqual(run([])[0]["release"], "none")


class Usage(unittest.TestCase):
    def test_days_and_costs(self):
        u = health.usage_summary({
            "wakes": [{"at": "2026-01-10T08:00:00Z", "kind": "sweep", "acted": True},
                      {"at": "2026-01-10T09:00:00Z", "kind": "sweep", "acted": False}],
            "costs": [{"at": "2026-01-09T22:00:00Z", "session": "a", "total_usd": 5, "context": 100},
                      {"at": "2026-01-10T10:00:00Z", "session": "a", "total_usd": 7.5, "context": 200, "sweep": 0.26},
                      {"at": "2026-01-10T11:00:00Z", "session": "b", "total_usd": 1, "context": 10}]}, NOW)
        self.assertEqual(len(u["days"]), 7)
        self.assertEqual(u["days"][-1], {"date": "2026-01-10", "kinds": {"sweep": 2}, "idle": 1, "cost": 3.5,
                                         "context": 10, "sweep": 0.26})
        self.assertEqual((u["days"][-2]["cost"], u["days"][-2]["context"], u["days"][-2]["sweep"]), (5, 100, None))
        self.assertEqual((u["threads"][0]["context_start"], u["threads"][0]["context_end"]), (100, 200))

    def test_secrets_warn_a_month_ahead(self):
        s = health.secret_rows({"secrets": [{"name": "A", "repo": REPO, "expires": "2026-02-10"},
                                            {"name": "B", "repo": REPO, "expires": "2026-02-11"},
                                            {"name": "C", "repo": REPO, "expires": None}]}, NOW)
        self.assertEqual([(x["name"], x["warn"]) for x in s], [("A", True), ("B", False), ("C", False)])


if __name__ == "__main__":
    unittest.main()
