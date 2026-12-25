#!/usr/bin/env python3
"""Tests for the explain-ci trial: what evidence.py gathers and refuses, and
that the compiled workflow still has the limits it was reviewed with.

    python3 tests/explain_ci.py
"""

import copy
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, ".github", "explain-ci", "evidence.py")
sys.path.insert(0, os.path.dirname(SCRIPT))
import evidence  # noqa: E402

REPO = "Owner/app"
TRUSTED = {"owner", "claude[bot]"}
SHA = "a" * 40
RUN = {
    "id": 7,
    "name": "Test",
    "run_attempt": 2,
    "conclusion": "failure",
    "event": "pull_request",
    "head_sha": SHA,
    "pull_requests": [{"number": 5}],
}
PR = {
    "number": 5,
    "state": "open",
    "user": {"login": "Owner"},
    "head": {"sha": SHA, "repo": {"full_name": REPO}},
}


def stamped(*lines):
    return "\n".join(f"2026-12-24T10:00:00.0000000Z {line}" for line in lines)


class Decide(unittest.TestCase):
    def refuse(self, words, run=None, pr=None):
        go, reason = evidence.decide({**RUN, **(run or {})}, pr or PR, REPO, TRUSTED)
        self.assertFalse(go)
        self.assertIn(words, reason)

    def changed(self, **head):
        pr = copy.deepcopy(PR)
        pr["head"].update(head)
        return pr

    def test_explains_the_directors_and_the_build_loops_prs(self):
        for login in ("Owner", "claude[bot]"):
            pr = {**PR, "user": {"login": login}}
            self.assertTrue(evidence.decide(RUN, pr, REPO, TRUSTED)[0])

    def test_refuses_an_outsider(self):
        self.refuse("by stranger", pr={**PR, "user": {"login": "stranger"}})

    def test_refuses_a_fork_even_from_the_director(self):
        self.refuse("Owner/fork", pr=self.changed(repo={"full_name": "Owner/fork"}))
        self.refuse("deleted fork", pr=self.changed(repo=None))

    def test_refuses_an_outdated_failure(self):
        self.refuse("newer commit", pr=self.changed(sha="b" * 40))

    def test_refuses_runs_that_passed_or_were_not_for_a_pr(self):
        self.refuse("success", run={"conclusion": "success"})
        self.refuse("push", run={"event": "push"})

    def test_refuses_without_an_open_pr(self):
        go, reason = evidence.decide(RUN, None, REPO, TRUSTED)
        self.assertFalse(go)
        self.assertIn("no open pull request", reason)


class Trim(unittest.TestCase):
    def test_keeps_the_failing_step_only(self):
        log = stamped("##[group]Run setup", "noise", "##[group]Run tests", "FAIL x", "##[error]exit 1", "cleanup")
        self.assertEqual(evidence.trim_log(log, 1000), "##[group]Run tests\nFAIL x\n##[error]exit 1")

    def test_marks_the_gap_between_two_errors(self):
        log = stamped("##[group]Run a", "##[error]one", "skipped", "##[group]Run b", "##[error]two")
        self.assertIn("##[error]one\n[lines left out]\n##[group]Run b", evidence.trim_log(log, 1000))

    def test_no_error_line_gives_the_end(self):
        log = stamped(*[f"line {i}" for i in range(500)])
        got = evidence.trim_log(log, 100_000)
        self.assertTrue(got.endswith("line 499"))
        self.assertNotIn("line 100\n", got)

    def test_strips_colour_and_control_characters(self):
        self.assertEqual(evidence.clean("\x1b[31mred\x1b[0m\x07"), "red")

    def test_limits_hold(self):
        long = stamped("##[group]Run x", *["y" * 5000] * 200, "##[error]end")
        got = evidence.trim_log(long, 2000)
        self.assertLess(len(got), 2100)
        self.assertTrue(got.endswith("##[error]end"))
        files = [{"filename": f"f{i}", "status": "modified", "additions": 1, "deletions": 0, "patch": "z" * 900} for i in range(9)]
        self.assertLess(len(evidence.diff_text(files, 1000)), 2000)


GH = """#!/usr/bin/env python3
import os, sys
name = sys.argv[2].split("?")[0].replace("/", "_")
path = os.path.join(os.environ["FIX"], name)
if not os.path.exists(path):
    sys.exit("HTTP 404 " + name)
sys.stdout.write(open(path).read())
"""


class Script(unittest.TestCase):
    """The whole script, with GitHub stubbed."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.fix = os.path.join(self.dir, "fix")
        os.mkdir(self.fix)
        gh = self.write(os.path.join(self.dir, "gh"), GH)
        os.chmod(gh, os.stat(gh).st_mode | stat.S_IXUSR)
        job = {
            "id": 9,
            "name": "kit",
            "conclusion": "failure",
            "html_url": "https://github.com/Owner/app/job/9",
            "steps": [{"name": "Kit tests", "conclusion": "failure"}],
        }
        passed = {**job, "id": 8, "name": "fine", "conclusion": "success"}
        base = "repos_Owner_app_"
        self.answer(base + "pulls_5", PR)
        self.answer(base + "actions_runs_7_attempts_2_jobs", {"jobs": [passed, job]})
        self.answer(base + "pulls_5_files", [{"filename": "a.sh", "status": "modified", "additions": 1, "deletions": 0, "patch": "+boom"}])
        self.write(os.path.join(self.fix, base + "actions_jobs_9_logs"), stamped("##[group]Run t", "FAIL gate", "##[error]exit 1"))

    def write(self, path, text):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def answer(self, name, data):
        self.write(os.path.join(self.fix, name), json.dumps(data))

    def run_script(self, run=RUN):
        event = self.write(os.path.join(self.dir, "event.json"), json.dumps({"workflow_run": run}))
        env = {
            **os.environ,
            "PATH": self.dir + os.pathsep + os.environ["PATH"],
            "FIX": self.fix,
            "GITHUB_REPOSITORY": REPO,
            "DIRECTOR": "owner",
            "BOTS": "claude[bot]",
            "GITHUB_OUTPUT": os.path.join(self.dir, "output"),
        }
        self.out = os.path.join(self.dir, "out")
        return subprocess.run([sys.executable, SCRIPT, event, self.out], env=env, capture_output=True, text=True)

    def test_writes_the_failed_job_and_the_diff(self):
        done = self.run_script()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("go=true", done.stdout)
        self.assertIn("pr=5", done.stdout)
        with open(os.path.join(self.out, "evidence.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("Failed step: Kit tests", text)
        self.assertIn("FAIL gate", text)
        self.assertIn("+boom", text)
        self.assertNotIn("Job: fine", text)

    def test_writes_nothing_for_an_outsider(self):
        self.answer("repos_Owner_app_pulls_5", {**PR, "user": {"login": "stranger"}})
        done = self.run_script()
        self.assertIn("go=false", done.stdout)
        self.assertFalse(os.path.exists(self.out))

    def test_a_closed_pr_is_left_alone(self):
        self.answer("repos_Owner_app_pulls_5", {**PR, "state": "closed"})
        self.assertIn("go=false", self.run_script().stdout)

    def test_fails_when_github_cannot_be_read(self):
        os.remove(os.path.join(self.fix, "repos_Owner_app_pulls_5"))
        done = self.run_script()
        self.assertEqual(done.returncode, 1)
        self.assertIn("couldn't be read", done.stderr)


class Compiled(unittest.TestCase):
    """The lock file is generated, so a recompile could loosen it unnoticed."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, ".github", "workflows", "explain-ci.lock.yml"), encoding="utf-8") as f:
            cls.lock = f.read()

    def job(self, name):
        found = re.search(rf"^  {name}:\n(.*?)(?=^  \w+:\n|\Z)", self.lock, re.M | re.S)
        self.assertIsNotNone(found, name)
        return found.group(1)

    def permissions(self, name):
        block = re.search(r"^    permissions:\n((?:      .*\n)+)", self.job(name), re.M).group(1)
        return dict(re.findall(r"^\s+([\w-]+): (\w+)", block, re.M))

    def test_off_until_the_switch_is_on(self):
        self.assertIn("vars.EXPLAIN_CI == 'on'", self.job("evidence"))
        self.assertIn("needs.evidence.outputs.go == 'true'", self.job("activation"))
        self.assertIn("needs.evidence.outputs.go == 'true'", self.job("agent"))

    def test_the_model_jobs_can_only_read(self):
        self.assertEqual(self.permissions("agent"), {"contents": "read"})
        self.assertEqual(self.permissions("detection"), {"contents": "read"})

    def test_the_agent_has_no_shell_or_web(self):
        denied = re.search(r"--disallowed-tools (\S+)", self.job("agent")).group(1).split(",")
        for tool in ("Bash", "WebFetch", "WebSearch", "Write"):
            self.assertIn(tool, denied)

    def test_one_comment_is_the_only_output(self):
        manifest = json.loads(re.search(r"^# gh-aw-manifest: (.*)$", self.lock, re.M).group(1))
        self.assertEqual(manifest["mcp_servers"], [{"name": "safeoutputs", "tools": ["add_comment", "noop"]}])
        self.assertEqual(manifest["threat_detection"], {"mode": "enabled"})

    def test_every_action_is_pinned(self):
        for ref in re.findall(r"uses: \S+@(\S+)", self.lock):
            self.assertRegex(ref, r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
