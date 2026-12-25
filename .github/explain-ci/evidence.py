#!/usr/bin/env python3
"""Gathers what the explain-ci workflow reads about one failed CI run.

Runs before the agent, with no model involved. It decides whether the run is
worth explaining, then writes one file holding the failed steps' log lines and
the PR's diff, cut to a fixed size. The agent sees that file and nothing else.

    evidence.py EVENT.json OUT_DIR

EVENT.json is the workflow_run event. Environment: GH_TOKEN, GITHUB_REPOSITORY,
DIRECTOR (a login) and BOTS (a comma list of the build loop's logins). Prints
go=true|false, reason, pr and sha, and adds them to GITHUB_OUTPUT when set.
Exits 1 only if GitHub can't be read.
"""

import json
import os
import re
import subprocess
import sys

LOG_LIMIT = 40_000  # characters of log, shared between the failed jobs
DIFF_LIMIT = 30_000  # characters of diff
LINE_LIMIT = 500  # characters of any one line
MAX_JOBS = 4
BEFORE_ERROR = 120  # lines kept before a step's error
FAILED = ("failure", "timed_out")

STAMP = re.compile(r"^\ufeff?\d{4}-\d\d-\d\dT[\d:.]+Z ")
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def decide(run, pr, repo, trusted):
    """Whether to explain this run, and why not. pr is the open PR, or None."""
    if run["conclusion"] not in FAILED:
        return False, f"the run ended {run['conclusion']}"
    if run["event"] != "pull_request":
        return False, f"the run was for {run['event']}, not a pull request"
    if pr is None:
        return False, "no open pull request for this commit"
    head = (pr["head"].get("repo") or {}).get("full_name") or "a deleted fork"
    if head.lower() != repo.lower():
        return False, f"the branch is in {head}"
    author = pr["user"]["login"]
    if author.lower() not in trusted:
        return False, f"the pull request is by {author}"
    if pr["head"]["sha"] != run["head_sha"]:
        return False, "the pull request has a newer commit"
    return True, "explain it"


def clean(line):
    line = CONTROL.sub("", ANSI.sub("", STAMP.sub("", line)))
    return line if len(line) <= LINE_LIMIT else line[:LINE_LIMIT] + " [line cut]"


def step_start(lines, error):
    """Where the failing step begins, or BEFORE_ERROR lines back if that's nearer."""
    first = max(0, error - BEFORE_ERROR)
    for i in range(error, first, -1):
        if lines[i].startswith("##[group]Run "):
            return i
    return first


def trim_log(text, limit):
    """The lines leading up to each error, or the end of the log if none."""
    lines = [clean(line) for line in text.split("\n")]
    errors = [i for i, line in enumerate(lines) if line.startswith("##[error]")]
    if errors:
        keep = sorted({j for i in errors for j in range(step_start(lines, i), i + 1)})
    else:
        keep = list(range(max(0, len(lines) - BEFORE_ERROR), len(lines)))
    out, last = [], None
    for i in keep:
        if last is not None and i != last + 1:
            out.append("[lines left out]")
        out.append(lines[i])
        last = i
    return cut_front("\n".join(out), limit)


def cut_front(text, limit):
    """Keep the end: a failure is explained by what comes last."""
    return text if len(text) <= limit else "[start left out]\n" + text[-limit:]


def diff_text(files, limit):
    parts, left = [], limit
    for f in files:
        part = f"### {f['filename']} ({f['status']}, +{f['additions']} -{f['deletions']})\n"
        patch = f.get("patch") or "[no text diff]"
        if len(patch) > left:
            patch = patch[: max(left, 0)] + "\n[diff cut]"
        left -= len(patch)
        parts.append(part + patch)
    return "\n\n".join(parts)


def report(run, jobs, logs, files):
    """The evidence file. jobs are the failed ones; logs maps job id to text."""
    share = LOG_LIMIT // max(1, min(len(jobs), MAX_JOBS))
    out = [
        "# Evidence",
        f"Workflow: {run['name']}, attempt {run['run_attempt']}, commit {run['head_sha'][:7]}",
        "",
        "## Failed jobs",
    ]
    for job in jobs[:MAX_JOBS]:
        steps = [s["name"] for s in job.get("steps") or [] if s["conclusion"] in FAILED]
        out += [
            "",
            f"### Job: {job['name']}",
            f"Link: {job['html_url']}",
            f"Failed step: {', '.join(steps) or 'not recorded'}",
            "",
            trim_log(logs.get(job["id"], "[the log could not be read]"), share),
        ]
    if len(jobs) > MAX_JOBS:
        out += ["", "Also failed: " + ", ".join(j["name"] for j in jobs[MAX_JOBS:])]
    out += ["", "## What the pull request changes", "", diff_text(files, DIFF_LIMIT)]
    return "\n".join(out) + "\n"


def gh(path, raw=False):
    done = subprocess.run(["gh", "api", path], capture_output=True, check=True)
    text = done.stdout.decode("utf-8", "replace")
    return text if raw else json.loads(text)


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        run = json.load(f)["workflow_run"]
    out_dir = sys.argv[2]
    repo = os.environ["GITHUB_REPOSITORY"]
    names = [os.environ["DIRECTOR"], *os.environ.get("BOTS", "").split(",")]
    trusted = {n.strip().lower() for n in names if n.strip()}

    # The event lists only pull requests from this repo's own branches.
    listed = run.get("pull_requests") or []
    pr = gh(f"repos/{repo}/pulls/{int(listed[0]['number'])}") if listed else None
    if pr and pr["state"] != "open":
        pr = None
    go, reason = decide(run, pr, repo, trusted)

    if go:
        attempt = f"repos/{repo}/actions/runs/{run['id']}/attempts/{run['run_attempt']}"
        jobs = [j for j in gh(f"{attempt}/jobs?per_page=100")["jobs"] if j["conclusion"] in FAILED]
        logs = {}
        for job in jobs[:MAX_JOBS]:
            try:
                logs[job["id"]] = gh(f"repos/{repo}/actions/jobs/{job['id']}/logs", raw=True)
            except subprocess.CalledProcessError:
                pass
        if not logs:
            go, reason = False, "no failed job left a log"
        else:
            files = gh(f"repos/{repo}/pulls/{pr['number']}/files?per_page=100")
            os.makedirs(out_dir, exist_ok=True)
            with open(os.path.join(out_dir, "evidence.md"), "w", encoding="utf-8") as f:
                f.write(report(run, jobs, logs, files))

    result = {
        "go": "true" if go else "false",
        "reason": reason,
        "pr": pr["number"] if go else "",
        "sha": run["head_sha"] if go else "",
    }
    text = "".join(f"{k}={v}\n" for k, v in result.items())
    print(text, end="")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(text)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit("GitHub couldn't be read: " + error.stderr.decode("utf-8", "replace")[:300])
