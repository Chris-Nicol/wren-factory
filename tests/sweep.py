#!/usr/bin/env python3
"""Tests for skills/orchestrate-factory/sweep.py and blockers.py, with GitHub stubbed."""
import base64
import datetime as dt
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "skills/orchestrate-factory"))
import blockers  # noqa: E402
import health  # noqa: E402
import sweep  # noqa: E402

NOW = dt.datetime(2026, 1, 10, 12, 0, tzinfo=dt.timezone.utc)
APP, API = "owner/app", "owner/api"


def issue(n, *labels, body="", state="open", repo=APP, user="Owner", **more):
    return {"number": n, "title": f"Item {n}", "body": body, "state": state, "labels": [{"name": l} for l in labels],
            "html_url": f"https://github.com/{repo}/issues/{n}", "user": {"login": user},
            "created_at": "2026-01-09T00:00:00Z", **more}


def queued(n, body, *labels, **more):
    return issue(n, "stage: defining", "lane: feature", *labels, body=body, **more)


class Factory:
    """A fake GitHub. PRs merged into next are given as body texts."""

    def __init__(self, issues, merged=(), prs=(), runs=(), ahead=1, api=(), ci="success"):
        self.issues = {APP: {i["number"]: i for i in issues}, API: {i["number"]: i for i in api}}
        self.merged, self.prs, self.runs, self.ahead, self.ci = merged, {p["number"]: p for p in prs}, runs, ahead, ci
        self.asked, self.broken = [], set()

    def get(self, url):
        self.asked.append(url)
        path, _, query = url.partition("?")
        parts = path.split("/")
        repo, rest = "/".join(parts[1:3]), parts[3:]
        if repo in self.broken:
            raise RuntimeError("HTTP 502")
        here = repo == APP
        if rest == ["issues"]:
            prs = [{**p, "pull_request": {}} for p in self.prs.values()] if here else []
            return [i for i in self.issues[repo].values() if i["state"] == "open"] + prs
        if rest[0] == "issues" and rest[-1] == "events":
            return []
        if rest[0] == "issues" and rest[-1] == "blocked_by":
            return self.issues[repo][int(rest[1])]["links"]
        if rest[0] == "issues":
            if int(rest[1]) not in self.issues[repo]:
                raise health.NotFound(url)
            return self.issues[repo][int(rest[1])]
        if rest == ["pulls"]:
            return [{"title": "PR", "body": b, "merged_at": "x"} for b in self.merged] if here else []
        if rest[0] == "pulls":
            return {**self.prs[int(rest[1])], "head": {"sha": "s", "ref": "feat/x", "repo": {"full_name": repo}}}
        if rest[-1] == "check-runs":
            return {"check_runs": [{"name": "ci", "id": 1, "status": "completed", "conclusion": self.ci,
                                    "completed_at": "2026-01-10T11:50:00Z"}]}
        if rest[-1] == "runs":
            return {"workflow_runs": list(self.runs) if here else []}
        if rest[-1] == "factory.yml":
            return {"content": base64.b64encode(b"needs_label: needs-owner\ngate:\n  self_merge: medium\n").decode()}
        if rest[0] == "compare":
            n = self.ahead if here else 0
            return {"ahead_by": n, "files": [{"filename": "src/a.ts"}] * n,
                    "commits": [{"commit": {"committer": {"date": "2026-01-10T09:00:00Z"}}}] * n}
        raise AssertionError(url)

    def sweep(self, seen=None):
        detail = {}
        snap = health.snapshot({"repos": {APP: {}, API: {}}}, {}, "Owner", "needs-owner", NOW, self.get, (), detail)
        self.snap, self.detail = snap, detail
        return sweep.report(snap, detail, seen or {}, NOW)


def section(text, name):
    lines = text.split("\n")
    if name not in lines:
        return []
    rest = lines[lines.index(name) + 1:]
    return [l for l in rest[:next((i for i, l in enumerate(rest) if not l.startswith("- ")), None)]]


class Parse(unittest.TestCase):
    def parsed(self, body):
        return [(r, n, c) for r, n, c in blockers.parse(body, APP)[0]]

    def test_the_agreed_line(self):
        self.assertEqual(self.parsed("Depends on: #5 in `next` and #6 released."), [(APP, 5, "next"), (APP, 6, "released")])
        self.assertEqual(self.parsed("x\n**Depends on:** #5, #6 in `next`."), [(APP, 5, "next"), (APP, 6, "next")])
        self.assertEqual(self.parsed("Depends on: owner/api#7 released"), [(API, 7, "released")])
        self.assertEqual(self.parsed("Depends on: https://github.com/Owner/api/issues/7 released"), [(API, 7, "released")])
        self.assertEqual(self.parsed("Depends on: nothing."), [])
        self.assertFalse(blockers.parse("Depends on: #5 in `next`.", APP)[1])

    def test_other_wordings_are_read_and_marked_loose(self):
        body = ("Starts after: #191, #192 (in `next`; #3 and #5 also need their predecessor released).\n\n"
                "Also starts after #158 (closed windows) is in `next`, since it changes the page.")
        self.assertEqual(self.parsed(body), [(APP, 191, "next"), (APP, 192, "next"), (APP, 158, "next")])
        self.assertTrue(blockers.parse(body, APP)[1])
        self.assertEqual(self.parsed("Sets work. Needs owner/api#191 released first."), [(API, 191, "released")])

    def test_ordinary_mentions_are_not_blockers(self):
        self.assertEqual(self.parsed("Part C of #204. See #12 and PR #13."), [])


class Blocked(unittest.TestCase):
    # The case this script was written for: two merged builds, and two issues
    # queued behind the release that would ship them. Nothing here had changed.
    def waiting_on_a_release(self, **kw):
        return Factory([issue(205, "stage: review"), issue(206, "stage: review"),
                        queued(207, "Depends on: #205 in `next` and #206 released."),
                        queued(213, "Depends on: #207 in `next`.")],
                       merged=["Closes #205", "Closes #206"], **kw)

    def test_a_release_names_every_issue_it_clears(self):
        f = self.waiting_on_a_release()
        text, seen = f.sweep()
        self.assertEqual(section(text, "BLOCKED ON THE DIRECTOR"),
                         ["- NEW Run the app release. Clears: app #207 Item 207; app #213 Item 213 (behind #207)"])
        self.assertEqual([(x["number"], x["why"]) for x in f.snap["stuck"]],
                         [(207, "Blocked. Run the app release"), (213, "Blocked. Run the app release (behind #207)")])
        # It is still there on the next sweep, though nothing changed.
        text, _ = f.sweep(seen)
        self.assertEqual(len(section(text, "BLOCKED ON THE DIRECTOR")), 1)
        self.assertNotIn("NEW", text)
        self.assertIn("Nothing new.", text)

    def test_nothing_is_read_with_a_since_filter(self):
        f = self.waiting_on_a_release()
        f.sweep()
        self.assertFalse([u for u in f.asked if "since=" in u])

    def test_a_running_release_is_not_an_ask(self):
        run = {"id": 1, "name": "Release", "status": "in_progress", "conclusion": None, "display_title": "Release"}
        text, _ = self.waiting_on_a_release(runs=[run]).sweep()
        self.assertEqual(section(text, "BLOCKED ON THE DIRECTOR"), [])
        self.assertIn("the app release that is running", text)

    def test_once_released_the_first_starts_and_the_second_queues(self):
        f = Factory([issue(205, "stage: shipped", state="closed"), issue(206, "stage: shipped", state="closed"),
                     queued(207, "Depends on: #205 in `next` and #206 released."),
                     queued(213, "Depends on: #207 in `next`.")], ahead=0)
        text, _ = f.sweep()
        self.assertEqual(section(text, "YOURS"), ["- NEW Start app #207 Item 207: #205, #206 met."])
        self.assertEqual(section(text, "QUEUED, NOTHING TO ASK"), ["- NEW Start app#207. Clears: app #213 Item 213"])
        self.assertEqual(f.snap["stuck"], [])

    def why(self, blocker, **kw):
        f = Factory([blocker, queued(9, "Depends on: #5 in `next`.")], **kw)
        f.sweep()
        return [(b["who"], b["steps"]) for b in f.detail["blocked"]]

    def test_each_state_a_blocker_can_be_in(self):
        pr = lambda *labels: issue(7, *labels, body="Closes #5")
        self.assertEqual(self.why(issue(5, "stage: building")), [("crew", ["app#5 to be built"])])
        self.assertEqual(self.why(issue(5, "stage: building", "needs-owner")), [("director", ["Answer the question on app#5"])])
        self.assertEqual(self.why(issue(5, "stage: review"), prs=[pr("size: big")]), [("director", ["Sign off and merge: app PR 7"])])
        self.assertEqual(self.why(issue(5, "stage: review"), prs=[pr("size: medium")]), [("crew", ["app PR 7 to finish its checks"])])
        self.assertEqual(self.why(issue(5, "stage: review"), prs=[pr("size: medium")], ci="failure"),
                         [("wren", ["Checks are failing: app PR 7"])])
        self.assertEqual(self.why(issue(5, "stage: idea")), [("director", ["Agree app#5, which nobody has started"])])
        self.assertEqual(self.why(issue(5, "stage: defining", state="closed", state_reason="not_planned")),
                         [("director", ["app#5 was closed without shipping: park what it held, or start it anyway"])])
        # Merged once, then sent back to be rebuilt.
        self.assertEqual(self.why(issue(5, "stage: ready"), merged=["Closes #5"]), [("crew", ["app#5 to be built"])])
        # #55 merging says nothing about #5.
        self.assertEqual(self.why(issue(5, "stage: building"), merged=["Closes #55"]), [("crew", ["app#5 to be built"])])

    def test_across_repos_links_and_loops(self):
        f = Factory([issue(5, "stage: review")], merged=["Closes #5"],
                    api=[queued(30, "Needs owner/app#5 released first.", repo=API)])
        text, _ = f.sweep()
        self.assertIn("Run the app release. Clears: api #30 Item 30", text)
        link = {"number": 5, "repository_url": f"https://api.github.com/repos/{APP}"}
        f = Factory([issue(5, "stage: review"),
                     queued(9, "No line.", issue_dependencies_summary={"total_blocked_by": 1}, links=[link])], merged=["Closes #5"])
        f.sweep()
        self.assertEqual(f.detail["blocked"][0]["steps"], ["Run the app release"])
        f = Factory([queued(1, "Depends on: #2 released."), queued(2, "Depends on: #1 released.")])
        f.sweep()
        self.assertIn("waits on itself", f.detail["blocked"][0]["steps"][0])

    def test_who_is_left_out(self):
        f = Factory([issue(1, "stage: defining", "roadmap"), queued(2, "", user="stranger"), queued(3, "", "needs-owner"),
                     queued(4, "")])
        f.sweep()
        self.assertEqual([x["number"] for x in f.detail["idle"]], [4])


class Report(unittest.TestCase):
    def test_changes_between_sweeps(self):
        _, seen = Factory([issue(1, "stage: ready"), issue(2, "roadmap", "stage: idea"), issue(3, "stage: review")]).sweep()
        text, _ = Factory([issue(1, "stage: review"), issue(2, "roadmap", "stage: defining"),
                           issue(3, "stage: shipped", state="closed")], ahead=0, prs=[issue(7, "size: medium", body="Closes #1")]).sweep(seen)
        self.assertEqual(section(text, "CHANGED"), [
            "- app #1 Item 1: -stage: ready, +stage: review",
            "- app #2 Item 2: -stage: idea, +stage: defining",
            "- app #3 Item 3: no longer open",
            "- app PR #7 Item 7: opened [size: medium], checks green",
            "- app: next is 0 ahead of main (was 1)"])
        self.assertIn("ROADMAPS TO SYNC: app", text)

    def test_a_stray_push_is_new_once_and_never_quiet_when_new(self):
        f = Factory([issue(1, "stage: idea")], ahead=0)
        _, seen = f.sweep()
        stray = [("push owner/app 1", "app: Owner pushed straight to main")]
        text, seen = sweep.report(f.snap, f.detail, seen, NOW, (), stray)
        self.assertEqual(section(text, "PUSHED PAST THE RULES"), ["- NEW app: Owner pushed straight to main"])
        self.assertNotIn("Nothing new", text)
        text, _ = sweep.report(f.snap, f.detail, seen, NOW, (), stray)
        self.assertEqual(section(text, "PUSHED PAST THE RULES"), ["- app: Owner pushed straight to main"])

    def test_parents_in_review_are_listed_every_time(self):
        f = Factory([issue(44, "roadmap", "stage: review")], ahead=0)
        text, seen = f.sweep()
        self.assertEqual(len(section(text, "PARENTS TO REVIEW AND CLOSE")), 1)
        text, _ = f.sweep(seen)
        self.assertEqual(section(text, "PARENTS TO REVIEW AND CLOSE"),
                         [f"- app #44 Item 44 (36h) https://github.com/{APP}/issues/44"])
        self.assertIn("0 waiting · 0 stuck · 1 parents to review", text)

    def test_a_repo_that_cannot_be_read_is_never_quiet(self):
        f = Factory([issue(1, "stage: idea")], ahead=0)
        _, seen = f.sweep()
        f.broken.add(APP)
        text, after = f.sweep(seen)
        self.assertIn(f"COULDN'T READ {APP}", text)
        self.assertNotIn("Nothing new", text)
        self.assertEqual(after["repos"][APP], seen["repos"][APP])


if __name__ == "__main__":
    unittest.main()
