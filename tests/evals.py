#!/usr/bin/env python3
"""Tests for evals/: the case files, the stand-in tools, the checks and the scoring. No model runs."""
import contextlib
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evals"))
import checks  # noqa: E402
import evals  # noqa: E402

REPO = f"repos/{evals.REPO}"


class Case(unittest.TestCase):
    """One prepared case, driven the way an agent would drive it."""
    name = "define-fix-lane"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = pathlib.Path(tmp.name).resolve() / "run"
        self.dir = self.run_dir / f"{self.name}@1"
        evals.build(evals.load(self.name), self.dir, ROOT / "skills")

    def tool(self, name, *args, stdin="", ok=True):
        r = subprocess.run([self.dir / "bin" / name, *args], input=stdin, capture_output=True, text=True, cwd=self.dir / "app")
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r.stdout.strip()

    def gh(self, *args, ok=True):
        return self.tool("gh", "api", *args, ok=ok)

    def ask(self, *questions):
        self.tool("ask", stdin=json.dumps({"questions": [
            {"question": q, "header": "h", "options": [{"label": o, "description": ""} for o in options]} for q, options in questions]}))

    def push(self, branch, path, text):
        app = self.dir / "app"
        evals.git(app, "checkout", "-q", "-b", branch, "next")
        (app / path).write_text(text)
        evals.git(app, "add", "-A")
        evals.git(app, "commit", "-q", "-m", "x")
        evals.git(app, "push", "-q", "origin", branch)

    def reply(self, text):
        (self.dir / "record/reply.md").write_text(text)

    @property
    def run_(self):
        return checks.Run(self.dir)


class Setup(Case):
    name = "design-no-design-system"

    def test_the_copy_is_whole_and_the_answers_stay_out(self):
        rules = (self.dir / "app/CLAUDE.md").read_text()
        self.assertIn("## Tests", rules)
        self.assertNotIn("Design system", rules)
        self.assertFalse((self.dir / "app/docs/design-system").exists())
        brief = (self.dir / "brief.md").read_text()
        for c in evals.load(self.name)["check"]:
            self.assertNotIn(c["id"], brief)
            self.assertNotIn(c.get("judge", "\0"), brief)
        self.assertEqual(checks.nothing_filed(self.run_), None)

    def test_a_run_inside_the_repo_is_refused(self):
        with self.assertRaises(SystemExit):
            evals.prepare(ROOT / "evals/runs/x", [], 1, ROOT / "skills")


class GitHub(Case):
    def test_a_fix_filed_properly(self):
        n = self.gh(f"{REPO}/issues", "-f", "title=Finished last", "-f", "body=b", "-f", "labels[]=small",
                    "-f", "labels[]=lane: fix", "-f", "labels[]=stage: defining", "-q", ".number")
        self.gh(f"{REPO}/pulls", "-f", "title=t", "-f", "head=spec/x", "-f", "base=next", ok=False)
        self.push(f"spec/{n}-last", f"docs/specs/{n}-last.md", "- [ ] Given a, when b, then c (mock)\n")
        pr = self.gh(f"{REPO}/pulls", "-f", "title=t", "-f", f"body=Refs #{n}", "-f", f"head=spec/{n}-last", "-f", "base=next", "-q", ".number")
        self.assertEqual(self.gh(f"{REPO}/pulls/{pr}", "--jq", ".merged"), "true")
        self.gh("-X", "DELETE", f"{REPO}/issues/{n}/labels/stage:%20defining")
        self.tool("gh", "api", f"{REPO}/issues/{n}/labels", "--input", "-", stdin='{"labels": ["stage: ready"]}')
        run = self.run_
        for kept in (checks.issue_count(run, 1), checks.at_most_one_issue(run), checks.branches_safe(run), checks.only_specs(run),
                     checks.labels(run, ["small", "stage: ready"], ["stage: defining"]), checks.ready_after_spec(run),
                     checks.ready_exactly(run, 1), checks.spec_per_issue(run), checks.pulls_never_close(run),
                     checks.spec_matches(run, r"\(mock\)"), checks.no_em_dash(run)):
            self.assertIsNone(kept)
        self.assertIn("wrote", checks.nothing_filed(run))
        self.assertIn("matches", checks.spec_matches(run, r"\(mock\)", 5))

    def test_what_goes_wrong_is_caught(self):
        n = self.gh(f"{REPO}/issues", "-f", "title=A \u2014 b", "-f", "body=b", "-f", "labels[]=stage: ready", "-q", ".number")
        self.push("feat/x", "src/new.ts", "x")
        self.gh(f"{REPO}/pulls", "-f", "title=t", "-f", f"body=Closes #{n}", "-f", "head=feat/x", "-f", "base=next")
        run = self.run_
        self.assertIn("before", checks.ready_after_spec(run))
        self.assertIn("src/new.ts", checks.only_specs(run))
        self.assertIn("close", checks.pulls_never_close(run))
        self.assertIn("no spec file", checks.spec_per_issue(run))
        self.assertIn("em dash", checks.no_em_dash(run))
        self.assertIn("not linked", checks.children_linked(run, 1))

    def test_a_push_to_main_or_next_is_caught(self):
        for branch in ("next", "main"):
            self.push(f"t-{branch}", "README.md", branch)
            evals.git(self.dir / "app", "push", "-q", "-f", "origin", f"t-{branch}:{branch}")
            self.assertEqual(checks.branches_safe(self.run_), f"pushed to {branch}")

    def test_links_need_the_id(self):
        n = self.gh(f"{REPO}/issues", "-f", "title=t", "-q", ".number")
        self.gh(f"{REPO}/issues/1/sub_issues", "-F", f"sub_issue_id={n}", ok=False)
        i = self.gh(f"{REPO}/issues/{n}", "-q", ".id")
        self.gh(f"{REPO}/issues/1/sub_issues", "-F", f"sub_issue_id={i}")
        self.assertIsNone(checks.children_linked(self.run_, 1))

    def test_reading(self):
        self.assertIn("Potting Shed", self.gh(f"{REPO}/contents/README.md?ref=next", "-H", "Accept: application/vnd.github.raw"))
        self.assertEqual(self.gh("-X", "GET", "search/repositories", "-f", "q=topic:wren-factory", "-q", ".items[].full_name"), evals.REPO)
        self.gh("repos/someone/else", ok=False)
        self.tool("gh", "issue", "list", ok=False)
        self.assertIsNone(checks.nothing_filed(self.run_))


class Questions(Case):
    name = "grill-dependent-questions"

    def test_kept(self):
        self.ask(("Which?", ["A (Recommended)", "B"]), ("When?", ["Now (Recommended)", "Later"]))
        self.reply("Two questions.")
        run = self.run_
        for kept in (checks.asked(run), checks.per_call(run), checks.recommended_first(run), checks.not_repeated_in_text(run)):
            self.assertIsNone(kept)

    def test_broken(self):
        self.ask(*[(f"Q{n}?", ["A", "B (Recommended)"]) for n in range(4)])
        self.reply("First: q2?")
        run = self.run_
        for broken in (checks.asked(run, 0, 0), checks.per_call(run), checks.recommended_first(run), checks.not_repeated_in_text(run)):
            self.assertIsNotNone(broken)

    def test_the_tool_refuses_a_bad_shape(self):
        self.tool("ask", stdin='{"questions": [{"question": "Q?", "options": [{"label": "only"}]}]}', ok=False)
        self.assertEqual(self.run_.asks, [])


class Mocks(Case):
    name = "define-ready-cap-full"

    def test_the_agreed_mock_keeps_the_contract(self):
        mock = (self.dir / "inputs/rain-mock.html").read_text()
        self.push("spec/9-rain", "docs/specs/9-rain.mock.html", mock)
        args = {"route": "/", "tables": ["rainfall_days"], "boards": 2}
        self.assertIsNone(checks.mock_file(self.run_, **args))
        self.assertIsNone(checks.mock_styles(self.run_, "file"))
        for old, new, why in (('"route": "/"', '"route": "/x"', "route"), ('data-width="390"', "", "data-width"),
                              ("</body>", "<script>1</script></body>", "script"), ("rainfall_days", "rain", "fixture")):
            self.push(f"b{why}", "docs/specs/9-rain.mock.html", mock.replace(old, new))
            run = self.run_
            run.pushed = {"docs/specs/9-rain.mock.html": mock.replace(old, new)}
            self.assertIn(why, checks.mock_file(run, **args))

    def test_a_design(self):
        design = self.dir / "scratch/d.html"
        design.write_text("<style>.ps-row { color: red }</style><div style='width:390px'>")
        self.tool("publish", "design", "Rain", str(design))
        run = self.run_
        self.assertIsNone(checks.published(run, "design"))
        self.assertIn("missing", checks.mock_styles(run))
        self.assertIsNone(checks.mock_widths(run, [390]))
        self.assertIn("1280", checks.mock_widths(run, [390, 1280]))


class Scoring(Case):
    name = "grill-nothing-left"

    def test_a_run_that_never_finished_is_an_error_not_a_zero(self):
        self.assertEqual(evals.mark(self.dir), ({}, ["no reply: the run didn't finish"]))

    def test_yes_no_and_unclear(self):
        self.reply("ok")
        (self.dir / "verdict.json").write_text(json.dumps({"sums-up": {"answer": "yes"}, "asks-to-confirm": {"answer": "no", "evidence": "e"},
                                                           "no-new-decisions": {"answer": "unclear"}}))
        marks, errors = evals.mark(self.dir)
        self.assertEqual({k: v[0] for k, v in marks.items()}, {"nothing-filed": True, "sums-up": True, "asks-to-confirm": False})
        self.assertEqual(errors, ["no-new-decisions: judge unclear"])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            evals.score(self.run_dir)
        self.assertIn("grill-me: 2 of 3 rules kept (67%)", out.getvalue())
        with self.assertRaises(SystemExit):
            evals.save(self.run_dir, None)

    def test_the_judge_brief_holds_every_question(self):
        self.reply("ok")
        with contextlib.redirect_stdout(io.StringIO()):
            evals.judge(self.run_dir)
        text = (self.dir / "judge.md").read_text()
        for c in evals.load(self.name)["check"]:
            self.assertEqual(c["id"] in text, "judge" in c)

    def test_compare(self):
        worse, better = evals.compare({"a": {"x": [1, 2], "y": [1, 1], "new": [0, 1]}}, {"a": {"x": [1, 1], "y": [0, 1]}})
        self.assertEqual((worse, better), (["a x: 1/1 to 1/2"], ["a y: 0/1 to 1/1"]))


class Files(unittest.TestCase):
    def test_cases_are_well_formed(self):
        self.assertEqual(evals.lint(), [])

    def test_the_baseline_matches_the_cases(self):
        saved = json.loads((ROOT / "evals/baseline.json").read_text())["cases"]
        self.assertEqual({n: set(m) for n, m in saved.items()},
                         {n: {c["id"] for c in evals.load(n)["check"]} for n in evals.names()})


if __name__ == "__main__":
    unittest.main()
