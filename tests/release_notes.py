#!/usr/bin/env python3
"""Tests for skills/launch-notes/release-notes.py, with GitHub stubbed."""
import base64
import importlib.util
import pathlib
import unittest

PATH = pathlib.Path(__file__).parent.parent / "skills/launch-notes/release-notes.py"
loaded = importlib.util.spec_from_file_location("release_notes", PATH)
rn = importlib.util.module_from_spec(loaded)
loaded.loader.exec_module(rn)

APP = "owner/app"
SPEC = "# Thing\n\n## Problem\n\nIt hurts.\n\n## Outcome\n\nIt stops.\n\n## Out of scope\n\n- Fixes docs/specs/{}-x.md\n"


def pr(n, body="", user="Owner", repo=APP, merged="x"):
    return {"number": n, "title": f"PR {n}", "body": body, "merged_at": merged,
            "user": {"login": user}, "head": {"repo": {"full_name": repo} if repo else None}}


class GitHub:
    """commits: list of the PRs each commit belongs to, oldest first."""

    def __init__(self, commits, specs=None, status="ahead", outsiders=(), short=False):
        self.commits, self.specs, self.status = commits, specs, status
        self.outsiders, self.short, self.asked = outsiders, short, []

    def get(self, url):
        self.asked.append(url)
        path, _, query = url.partition("?")
        rest = path.split("/", 3)[3]
        if rest == "activity":
            return [{"activity_type": "branch_creation", "before": "0", "after": "0"},
                    {"activity_type": "push", "before": "old", "after": "new"},
                    {"activity_type": "push", "before": "older", "after": "old"}]
        if rest.startswith("compare/"):
            page = int(query.split("&page=")[1])
            shas = [{"sha": f"c{i}"} for i in range(len(self.commits))]
            got = [] if self.short and page > 1 else shas[(page - 1) * rn.PAGE:page * rn.PAGE]
            total = len(shas) + (1 if self.short else 0)
            return {"status": self.status, "total_commits": total, "commits": got, "base_commit": {"sha": "full-base"}}
        if rest.startswith("commits/"):
            return self.commits[int(rest.split("/")[1][1:])]
        if rest.startswith("issues/"):
            n = int(rest.split("/")[1])
            return {"title": f"Item {n}", "body": "", "labels": [{"name": "lane: fix"}],
                    "user": {"login": "stranger" if n in self.outsiders else "Owner"}}
        if rest == "contents/docs/specs":
            if self.specs is None:
                raise rn.NotFound(url)
            return [{"name": f"{n}-x.md", "path": f"docs/specs/{n}-x.md"} for n in self.specs] + \
                   [{"name": "_template.md", "path": "docs/specs/_template.md"}]
        n = int(rest.split("/")[-1].split("-")[0])
        return {"content": base64.b64encode(self.specs[n].encode()).decode()}

    def facts(self, **more):
        return rn.facts(APP, "owner", get=self.get, **more)


class ReleaseNotes(unittest.TestCase):
    def test_last_release_by_default(self):
        gh = GitHub([[pr(1, "Closes #7")]])
        out = gh.facts()
        self.assertTrue(any("compare/old...new" in u for u in gh.asked))
        self.assertEqual((out["base"], out["head"]), ("full-base", "c0"))

    def test_since_covers_to_main(self):
        gh = GitHub([[pr(1, "Closes #7")]])
        gh.facts(since="abc")
        self.assertTrue(any("compare/abc...main" in u for u in gh.asked))
        self.assertFalse(any("activity" in u for u in gh.asked))

    def test_pr_with_many_commits_listed_once_with_its_spec(self):
        p = pr(1, "Closes #7")
        out = GitHub([[p], [p]], specs={7: SPEC}).facts()
        self.assertEqual(len(out["shipped"]), 1)
        item = out["shipped"][0]
        self.assertEqual(item["prs"], [{"number": 1, "title": "PR 1"}])
        self.assertEqual((item["problem"], item["outcome"]), ("It hurts.", "It stops."))

    def test_two_prs_for_one_issue(self):
        out = GitHub([[pr(1, "Closes #7")], [pr(2, "Fixes #7")]]).facts()
        self.assertEqual([p["number"] for p in out["shipped"][0]["prs"]], [1, 2])

    def test_no_spec_folder(self):
        item = GitHub([[pr(1, "Closes #7")]]).facts()["shipped"][0]
        self.assertEqual((item["spec"], item["outcome"]), ("", ""))

    def test_pr_closing_nothing_is_apart(self):
        out = GitHub([[pr(1, "Refs #7")]]).facts()
        self.assertEqual((out["shipped"], out["no_issue"]), ([], [{"number": 1, "title": "PR 1"}]))

    def test_unmerged_pr_ignored(self):
        out = GitHub([[pr(1, "Closes #7", merged=None)]]).facts()
        self.assertEqual((out["shipped"], out["no_issue"]), ([], []))

    def test_untrusted_words_never_passed_on(self):
        out = GitHub([[pr(1, "Closes #7", user="stranger")], [pr(2, "Closes #8", repo="fork/app")],
                      [pr(3, "Closes #9", repo=None)]]).facts()
        self.assertEqual((out["untrusted"], out["shipped"], out["no_issue"]), ([1, 2, 3], [], []))

    def test_build_loop_is_trusted(self):
        self.assertEqual(GitHub([[pr(1, "Closes #7", user="claude[bot]")]]).facts()["shipped"][0]["issue"], 7)

    def test_outsiders_issue_not_passed_on(self):
        out = GitHub([[pr(1, "Closes #7")]], outsiders=[7]).facts()
        self.assertEqual((out["shipped"], out["no_issue"][0]["number"]), ([], 1))

    def test_fix_to_work_in_the_same_range_is_related(self):
        out = GitHub([[pr(1, "Closes #7")], [pr(2, "Closes #8")]], specs={7: "none", 8: SPEC.format(7)}).facts()
        self.assertEqual([i["related"] for i in out["shipped"]], [[], [7]])

    def test_link_to_another_repo_is_not_related(self):
        out = GitHub([[pr(1, "Closes #7")], [pr(2, "Closes #8\nowner/api#7")]]).facts()
        self.assertEqual(out["shipped"][1]["related"], [])

    def test_pages_through_commits(self):
        out = GitHub([[pr(i + 1)] for i in range(rn.PAGE + 5)]).facts()
        self.assertEqual(len(out["no_issue"]), rn.PAGE + 5)

    def test_short_read_fails(self):
        with self.assertRaisesRegex(RuntimeError, "read 1 of 2"):
            GitHub([[pr(1)]], short=True).facts()

    def test_diverged_fails(self):
        with self.assertRaisesRegex(RuntimeError, "diverged"):
            GitHub([[pr(1)]], status="diverged").facts()

    def test_nothing_new(self):
        out = GitHub([], status="identical").facts(since="abc")
        self.assertEqual((out["head"], out["shipped"]), ("full-base", []))


if __name__ == "__main__":
    unittest.main()
