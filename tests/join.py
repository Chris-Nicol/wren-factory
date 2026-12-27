#!/usr/bin/env python3
"""Tests for skills/join-factory/join.py, with GitHub stubbed."""
import base64
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/join-factory"))
import join  # noqa: E402
from join import health  # noqa: E402

REPO, KIT = "owner/site", "owner/kit"
VALUES = {"app": "Site", "director": "owner", "check": "make test", "needs": "needs-owner", "kit": KIT, "tag": "v1.2.0"}


def whole():
    """Every file a member has, as {path: text}."""
    with tempfile.TemporaryDirectory() as d:
        pathlib.Path(d, "README.md").write_text("# Site\n")
        join.write(join.Local(d), VALUES, KIT)
        return {str(p.relative_to(d)): p.read_text() for p in pathlib.Path(d).rglob("*") if p.is_file()}


class GitHub:
    """A fake repo: branches as {name: files}."""

    def __init__(self, branches, labels=(), topics=(), secrets=None, behind=0):
        self.branches, self.labels, self.topics = branches, labels, topics
        self.secrets, self.behind = secrets, behind

    def get(self, url):
        path, _, query = url.partition("?")
        if path == f"repos/{KIT}/releases/latest":
            return {"tag_name": "v1.2.0"}
        rest = path.removeprefix(f"repos/{REPO}").strip("/")
        if not rest:
            return {"default_branch": "main", "topics": list(self.topics)}
        if rest.startswith("contents/"):
            files, want = self.branches[query.removeprefix("ref=")], rest.removeprefix("contents/")
            if want in files:
                return {"content": base64.b64encode(files[want].encode()).decode()}
            inside = [f for f in files if f.startswith(want + "/")]
            if inside:
                return [{"name": f.split("/")[-1]} for f in inside]
        elif rest.startswith("branches/") and rest.split("/")[1] in self.branches:
            return {}
        elif rest.startswith("compare/") and "next" in self.branches:
            return {"behind_by": self.behind}
        elif rest == "labels":
            return [{"name": n} for n in self.labels]
        elif rest == "actions/secrets":
            if self.secrets is None:
                raise RuntimeError("HTTP 403")
            return {"secrets": [{"name": n} for n in self.secrets]}
        raise health.NotFound(url)

    def check(self, **more):
        return join.check(REPO, KIT, get=self.get, **more)


ALL_LABELS = [n.format(needs="needs-owner") for n, _, _ in join.LABELS] + join.GATE_LABELS


def member(files=None, **more):
    files = files or whole()
    return GitHub({"main": files, "next": files}, **{"labels": ALL_LABELS, "topics": ["wren-factory"],
                                                     "secrets": [join.SECRET], **more})


def said(report, state=join.MISSING):
    return [f"{what}: {why}" for _, what, why, _ in report.having(state)]


class Check(unittest.TestCase):
    def test_an_empty_repo_lacks_everything(self):
        report, at, base = GitHub({"main": {}}).check()
        text = "\n".join(said(report))
        for want in [join.FACTORY, join.RULES, join.SPEC, "README.md", "build.yml", "ci.yml", "release.yml",
                     "branch `next`", "label `stage: ready`", "topic"]:
            self.assertIn(want, text)
        self.assertEqual((at, base), ("main", "main"))

    def test_a_member_lacks_nothing(self):
        report, at, base = member().check()
        self.assertEqual(said(report), [])
        self.assertEqual(said(report, join.UNREAD), [])
        self.assertEqual((at, base), ("next", "next"))

    def test_a_refused_read_is_neither_missing_nor_fine(self):
        report, _, _ = member(secrets=None).check()
        self.assertEqual(said(report), [])
        self.assertIn(join.SECRET, said(report, join.UNREAD)[0])

    def test_a_missing_rule_is_named(self):
        files = whole()
        files[join.RULES] = files[join.RULES].replace("stage: review", "stage: checking")
        report, _, _ = member(files).check()
        self.assertEqual(said(report), ["CLAUDE.md: doesn't state the six stage labels"])

    def test_headings_may_differ(self):
        files = whole()
        files[join.RULES] = files[join.RULES].replace("## How work flows", "## The way we work")
        self.assertEqual(said(member(files).check()[0]), [])

    def test_the_apps_own_needs_label(self):
        files = whole()
        files[join.FACTORY] = files[join.FACTORY].replace("needs-owner", "needs-ana")
        self.assertIn("label `needs-ana`: ", said(member(files).check()[0]))

    def test_next_behind_main(self):
        self.assertIn("3 commits behind", said(member(behind=3).check()[0])[0])

    def test_workflows_only_on_next_never_start(self):
        github = member()
        github.branches["main"] = {}
        report, _, base = github.check()
        self.assertIn("Build and Release on `main`", said(report)[0])
        self.assertEqual(base, "main")


class Workflows(unittest.TestCase):
    def gaps(self, path, old, new, settings=None):
        files = whole()
        self.assertIn(old, files[path])
        files[path] = files[path].replace(old, new)
        if settings:
            files[join.FACTORY] = files[join.FACTORY].replace(*settings)
        return said(member(files).check()[0])

    CI, BUILD = f"{join.FLOWS}/ci.yml", f"{join.FLOWS}/build.yml"

    def test_a_lost_permission(self):
        self.assertEqual(self.gaps(self.BUILD, "      issues: write\n", ""),
                         [f"{self.BUILD}: job `build`: needs `issues: write`"])

    def test_a_lost_secret(self):
        self.assertIn("doesn't pass CLAUDE_CODE_OAUTH_TOKEN",
                      self.gaps(self.BUILD, "      CLAUDE_CODE_OAUTH_TOKEN:", "      OTHER:")[0])

    def test_automerge_with_no_checks_of_the_apps_own(self):
        self.assertIn("waits for none of the app's own checks", self.gaps(self.CI, "needs: [app, gate]", "needs: [gate]")[0])

    def test_automerge_reads_issues_in_every_app(self):
        self.assertEqual(self.gaps(self.CI, "      issues: read\n", ""),
                         [f"{self.CI}: job `automerge`: needs `issues: read`"])

    def test_medium_needs_more_from_automerge(self):
        medium = ("max_files: 5", "max_files: 5\n  self_merge: medium")
        line = "      merges: ${{ needs.gate.outputs.merges }}\n"
        self.assertEqual(self.gaps(self.CI, line, "", medium), [f"{self.CI}: job `automerge`: doesn't pass `merges`"])
        self.assertEqual(self.gaps(self.CI, line, ""), [])

    def test_automerge_that_ignores_a_failed_gate(self):
        self.assertIn("runs even when `gate` failed",
                      self.gaps(self.CI, "      && needs.gate.result == 'success'\n", "")[0])

    def test_the_reviewer_judging_tests_needs_the_reviewer(self):
        self.assertIn("needs `gate.self_merge: medium` and `review.serve`",
                      self.gaps(join.FACTORY, "max_files: 5", "max_files: 5\n  changed_tests: reviewer")[0])

    def test_a_reviewer_switched_on_but_never_called(self):
        gaps = self.gaps(self.CI, "name: CI", "name: CI", ("build:\n", "review:\n  serve: make serve\n\nbuild:\n"))
        self.assertEqual(gaps, [f"{self.CI}: no job calls the kit's review.yml"])

    def test_pins_that_disagree(self):
        self.assertEqual(self.gaps(self.BUILD, "@v1.2.0", "@v1.1.0"), [f"{join.FLOWS}: kit pins disagree: v1.1.0, v1.2.0"])

    def test_node_without_a_lockfile(self):
        self.assertIn("no package-lock.json", self.gaps(join.FACTORY, "build:\n", "build:\n  node: 22\n")[0])


class Write(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = pathlib.Path(d.name)

    def test_existing_files_are_kept_and_nothing_is_left_to_fill(self):
        (self.dir / "README.md").write_text("# Mine\n")
        (self.dir / ".github").mkdir()
        (self.dir / ".github/pull_request_template.md").write_text("mine\n")
        done = dict(join.write(join.Local(self.dir), VALUES, KIT))
        self.assertNotIn(".github/pull_request_template.md", done)
        self.assertEqual((self.dir / ".github/pull_request_template.md").read_text(), "mine\n")
        for path in done:
            text = (self.dir / path).read_text()
            self.assertNotRegex(text, r"(?<!\$)\{\{", path)
            self.assertNotIn("<!-- states", text, path)
        report = join.Report()
        join.check_files(join.Local(self.dir), KIT, "v1.2.0", report)
        self.assertEqual(said(report), [])

    def test_only_the_missing_rules_are_added(self):
        text = whole()[join.RULES]
        cut = text[:text.index("## Branches")] + text[text.index("## What counts as small"):]
        (self.dir / join.RULES).write_text(cut)
        done = dict(join.write(join.Local(self.dir), VALUES, KIT))
        self.assertEqual(done[join.RULES], "added to")
        now = (self.dir / join.RULES).read_text()
        self.assertTrue(now.startswith(cut.rstrip("\n")))
        self.assertEqual(now.count("## Branches"), 1)
        self.assertEqual(now.count("## How work flows"), 1)

    def test_writing_twice_changes_nothing(self):
        join.write(join.Local(self.dir), VALUES, KIT)
        self.assertEqual(join.write(join.Local(self.dir), VALUES, KIT), [])

    def test_a_workflow_under_another_name_is_not_doubled(self):
        flows = self.dir / join.FLOWS
        flows.mkdir(parents=True)
        (flows / "checks.yml").write_text(whole()[f"{join.FLOWS}/ci.yml"])
        self.assertNotIn(f"{join.FLOWS}/ci.yml", dict(join.write(join.Local(self.dir), VALUES, KIT)))


if __name__ == "__main__":
    unittest.main()
