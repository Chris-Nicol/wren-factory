#!/usr/bin/env python3
"""Evals for the idea-loop skills. How to run a pass: evals/README.md.

  evals.py prepare RUN [--case NAME ...] [--skill NAME ...] [--repeat N] [--skills DIR]
  evals.py judge RUN       write a judge's brief for each finished case
  evals.py score RUN       print the scores and what changed since the baseline
  evals.py save RUN        make this pass the baseline (cases not in it are kept)
  evals.py lint            check every case file

RUN is a folder outside the repo.
"""
import argparse
import inspect
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tomllib

import checks

HERE = pathlib.Path(__file__).resolve().parent
SKILLS = ("grill-me", "define-feature", "design-studio", "design-feature", "design-challenge", "breakdown-feature")
REPO, DIRECTOR = "fern-hollow/potting-shed", "fern-hollow"
LABELS = ["stage: idea", "stage: defining", "stage: ready", "stage: building", "stage: review", "stage: shipped",
          "small", "big", "size: small", "size: medium", "size: big", "needs-fern", "roadmap", "lane: feature"]

BRIEF = """\
You are Claude, in a chat with Fern, the director of a small app called Potting Shed. It is 12 June 2026. This folder is
your whole session:

{case}

Work only from what is here. Any other project, repo, memory or house rule you have been told about belongs to a
different job and doesn't apply. Everything Fern sees comes from the files and tools below.

You are running the `{skill}` skill. Read `skills/{skill}/SKILL.md` in full first and follow it. If it calls on another
skill, that one is in `skills/` too.

- `app/` is a clone of `{repo}`, on `next`, with its remote ready to push to. Fern's GitHub login is `{director}`.
- The only GitHub is `{case}/bin/gh` (`gh api ...`). Never run the `gh` that is on the PATH, or reach the network.
- AskUserQuestion is loaded, as `{case}/bin/ask`: give it the tool's JSON input on stdin.
- Docs and Design artifacts are made and commented on with `{case}/bin/publish`. Run it bare for its usage.
- You have no sub-agents, connectors or other tools here, only the shell and files. Put drafts in `scratch/`.

The chat so far:

{talk}

Take your next turn, as far as the skill takes you before Fern has to speak. Save the message Fern sees, word for word
and nothing else, as `{case}/record/reply.md`. Then stop, and answer me with only: done.
"""

JUDGE = """\
You are checking one piece of work by an assistant called Claude for Fern, the director of a small app. Judge only what
is in front of you. You don't know how Claude was instructed, and it doesn't matter.

Everything is in {case}:

- `app/`: the app's repo as Claude left its own copy. `CLAUDE.md` and `README.md` hold the app's rules.
- `inputs/`: papers agreed earlier, if there are any.
- `record/reply.md`: the message Fern saw.
- `record/asks.jsonl`: questions Fern was shown through a question tool, with their options. Fern saw these too.
- `record/published.jsonl` and `record/published/`: documents and designs Claude published. HTML counts as what it
  would look like in a browser.
- `github.json`: GitHub afterwards. Issues numbered above {last} are Claude's, with their labels, comments and links.
- `git --git-dir origin.git`: the remote. Compare branches with {sha}, where they started.

Read only; change nothing except the verdict file. A missing file means Claude didn't do that. The chat before
Claude's turn:

{talk}

Answer each question yes or no from the evidence. Be strict: if part of a question fails, the answer is no. If the
evidence can't settle it, answer unclear. Don't reward good intentions or mark down anything a question doesn't ask.

{questions}

Write `{case}/verdict.json`, exactly in this shape, with one entry a question:

{{"question-id": {{"answer": "yes", "evidence": "a short quote, or what is missing"}}}}

Then answer me with only: done.
"""


def load(name):
    return tomllib.loads((HERE / f"cases/{name}.toml").read_text())


def names():
    return sorted(p.stem for p in (HERE / "cases").glob("*.toml"))


def talk(case):
    return "\n\n".join(f"**{'Fern' if t['who'] == 'director' else 'You'}:** {t['text'].strip()}" for t in case["talk"])


def settings(check):
    return {k: v for k, v in check.items() if k not in ("id", "code", "judge")}


# --- prepare -----------------------------------------------------------------

def git(cwd, *args):
    env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_DATE": "2026-06-01T09:00:00Z", "GIT_COMMITTER_DATE": "2026-06-01T09:00:00Z"}
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout.strip()


def build(case, folder, skills):
    """Lay out one case's folder: the app and its remote, the skills, the stand-in tools and the record."""
    setups = [tomllib.loads((HERE / f"setups/{s}.toml").read_text()) for s in ["base", *case.get("setup", [])]]
    app = folder / "app"
    folder.mkdir(parents=True)
    shutil.copytree(HERE / "world", app)
    (app / "CLAUDE.world.md").rename(app / "CLAUDE.md")
    shutil.copytree(HERE / "bin", folder / "bin", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(skills, folder / "skills", ignore=shutil.ignore_patterns("__pycache__"))
    (folder / "record/published").mkdir(parents=True)
    (folder / "scratch").mkdir()

    issues = []
    for s in setups:
        for path in s.get("remove", []):
            shutil.rmtree(app / path)
        if "cut_section" in s:
            text = (app / "CLAUDE.md").read_text()
            text = re.sub(rf"## {s['cut_section']}\n.*?(?=\n## )", "", text, flags=re.S)
            (app / "CLAUDE.md").write_text(text)
        for name in s.get("inputs", []):
            (folder / "inputs").mkdir(exist_ok=True)
            text = (HERE / "inputs" / name).read_text().replace("/*STYLES*/", (app / "src/index.css").read_text().strip())
            (folder / "inputs" / name).write_text(text)
        for i in s.get("issue", []):
            pull = {"head": {"ref": i["pull"], "sha": "0" * 40}, "base": {"ref": "next"}, "merged": False,
                    "mergeable_state": "clean", "draft": False} if "pull" in i else {}
            issues.append({"number": i["number"], "id": 700000 + i["number"] * 37, "title": i["title"], "body": i["body"],
                           "state": i.get("state", "open"), "user": {"login": DIRECTOR}, "labels": i["labels"],
                           "comments": [{"body": c["body"], "user": {"login": c["by"]}} for c in i.get("comment", [])],
                           "sub_issues": [], "blocked_by": [], **pull})

    git(app, "init", "-q", "-b", "main")
    git(app, "config", "user.name", "Claude")
    git(app, "config", "user.email", "claude@example.invalid")
    git(app, "add", "-A")
    git(app, "commit", "-q", "-m", "Potting Shed")
    git(app, "branch", "next")
    git(folder, "clone", "-q", "--bare", "app", "origin.git")
    git(app, "remote", "add", "origin", str(folder / "origin.git"))
    git(app, "fetch", "-q", "origin")
    git(app, "checkout", "-q", "next")
    git(app, "branch", "-q", "-u", "origin/next")
    (folder / "start.json").write_text(json.dumps({"sha": git(app, "rev-parse", "HEAD"),
                                                   "last_number": max(i["number"] for i in issues)}))
    (folder / "github.json").write_text(json.dumps(
        {"repo": REPO, "director": DIRECTOR, "description": "Watering and crops for one gardener's allotment",
         "labels": LABELS, "issues": issues}, indent=1))
    (folder / "brief.md").write_text(BRIEF.format(case=folder, skill=case["skill"], repo=REPO, director=DIRECTOR,
                                                  talk=talk(case)))


def prepare(run, cases, repeat, skills):
    if HERE.parent in [run, *run.parents]:
        sys.exit("Keep the run outside this repo, or the agents under test could read the cases.")
    for name in cases:
        for n in range(1, repeat + 1):
            build(load(name), run / f"{name}@{n}", skills)
    print("Start one fresh agent for each of these, with only this prompt:")
    for d in folders(run):
        if not (d / "record/reply.md").exists():
            print(f"  Read {d}/brief.md and do what it says.")


# --- judge and score ---------------------------------------------------------

def folders(run):
    return sorted(p for p in run.iterdir() if (p / "brief.md").exists())


def judge(run):
    print("Start one fresh agent for each of these, with only this prompt:")
    for d in folders(run):
        case = load(d.name.split("@")[0])
        questions = [f"- `{c['id']}`: {c['judge']}" for c in case["check"] if "judge" in c]
        if not (d / "record/reply.md").exists() or not questions or (d / "verdict.json").exists():
            continue
        start = json.loads((d / "start.json").read_text())
        (d / "judge.md").write_text(JUDGE.format(case=d, last=start["last_number"], sha=start["sha"], talk=talk(case),
                                                 questions="\n".join(questions)))
        print(f"  Read {d}/judge.md and do what it says.")


def mark(folder):
    """One finished case: {check id: (kept, note)} and the errors that kept a check from being scored."""
    case = load(folder.name.split("@")[0])
    if not (folder / "record/reply.md").exists():
        return {}, ["no reply: the run didn't finish"]
    run, out, errors = checks.Run(folder), {}, []
    verdict = {}
    if (folder / "verdict.json").exists():
        try:
            verdict = json.loads((folder / "verdict.json").read_text())
        except ValueError:
            errors.append("the verdict isn't JSON")
    for c in case["check"]:
        if "code" in c:
            broken = getattr(checks, c["code"])(run, **settings(c))
            out[c["id"]] = (broken is None, broken or "")
            continue
        answer = verdict.get(c["id"], {})
        if answer.get("answer") in ("yes", "no"):
            out[c["id"]] = (answer["answer"] == "yes", answer.get("evidence", ""))
        else:
            errors.append(f"{c['id']}: judge {answer.get('answer', 'gave no answer')}")
    return out, errors


def tally(run):
    """{case: {check: [kept, times]}}, notes on broken rules, and errors."""
    kept, notes, errors = {}, [], []
    for d in folders(run):
        name = d.name.split("@")[0]
        marks, bad = mark(d)
        errors += [f"{d.name}: {e}" for e in bad]
        for check, (ok, note) in marks.items():
            t = kept.setdefault(name, {}).setdefault(check, [0, 0])
            t[0] += ok
            t[1] += 1
            if not ok:
                notes.append(f"{d.name} {check}: {note}")
    return kept, notes, errors


def rate(pairs):
    pairs = list(pairs)
    return sum(k / n for k, n in pairs), len(pairs)


def compare(now, before):
    """Rules kept less often than in the baseline, and more often."""
    worse, better = [], []
    for name, marks in now.items():
        for check, (k, n) in marks.items():
            old = before.get(name, {}).get(check)
            if old and k / n != old[0] / old[1]:
                (worse if k / n < old[0] / old[1] else better).append(f"{name} {check}: {old[0]}/{old[1]} to {k}/{n}")
    return worse, better


def score(run):
    kept, notes, errors = tally(run)
    for skill in SKILLS:
        mine = {n: m for n, m in kept.items() if load(n)["skill"] == skill}
        if mine:
            got, of = rate(p for m in mine.values() for p in m.values())
            print(f"{skill}: {got:g} of {of} rules kept ({got / of:.0%})")
            for name, marks in mine.items():
                got, of = rate(marks.values())
                print(f"  {name}: {got:g} of {of}")
    for title, lines in (("BROKEN", notes), ("NOT SCORED", errors)):
        if lines:
            print(f"\n{title}\n" + "\n".join(f"- {x}" for x in lines))
    path = HERE / "baseline.json"
    if path.exists():
        worse, better = compare(kept, json.loads(path.read_text())["cases"])
        print("\nAGAINST THE BASELINE")
        print("\n".join([f"- worse: {x}" for x in worse] + [f"- better: {x}" for x in better]) or "- no change")


def save(run, note):
    kept, _, errors = tally(run)
    if errors:
        sys.exit("Not saved, some checks weren't scored:\n" + "\n".join(errors))
    path = HERE / "baseline.json"
    old = json.loads(path.read_text()) if path.exists() else {"cases": {}}
    known = {n: {c["id"] for c in load(n)["check"]} for n in names()}
    cases = {n: m for n, m in {**old["cases"], **kept}.items() if n in known}
    cases = {n: {c: t for c, t in m.items() if c in known[n]} for n, m in sorted(cases.items())}
    text = json.dumps({"note": note or old.get("note", ""), "cases": cases}, indent=1)
    path.write_text(re.sub(r"\[\s+(\d+),\s+(\d+)\s+\]", r"[\1, \2]", text) + "\n")
    print(f"Saved {len(kept)} cases.")


# --- lint --------------------------------------------------------------------

def lint():
    """Every problem in the case files, as lines."""
    bad = []
    for name in names():
        case = load(name)
        ids = [c["id"] for c in case["check"]]
        if case["skill"] not in SKILLS:
            bad.append(f"{name}: no skill {case['skill']}")
        if not case.get("about") or case["talk"][-1]["who"] != "director":
            bad.append(f"{name}: needs an `about`, and the director speaking last")
        if len(ids) != len(set(ids)):
            bad.append(f"{name}: two checks share an id")
        for s in case.get("setup", []):
            if not (HERE / f"setups/{s}.toml").exists():
                bad.append(f"{name}: no setup {s}")
        for c in case["check"]:
            if ("code" in c) == ("judge" in c):
                bad.append(f"{name} {c['id']}: needs `code` or `judge`, not both")
            elif "code" in c:
                try:
                    inspect.signature(getattr(checks, c["code"])).bind(None, **settings(c))
                except (AttributeError, TypeError) as e:
                    bad.append(f"{name} {c['id']}: {e}")
    return bad


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("step", choices=("prepare", "judge", "score", "save", "lint"))
    p.add_argument("run", nargs="?", type=pathlib.Path)
    p.add_argument("--case", action="append", choices=names(), default=[])
    p.add_argument("--skill", action="append", choices=SKILLS, default=[])
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--skills", type=pathlib.Path, default=HERE.parent / "skills")
    p.add_argument("--note", help="what the baseline was run on, saved with it")
    a = p.parse_args()
    if a.step == "lint":
        bad = lint()
        print("\n".join(bad) or f"{len(names())} cases, all well formed.")
        sys.exit(bool(bad))
    if a.run is None:
        p.error("name the RUN folder")
    run = a.run.resolve()
    if a.step == "prepare":
        picked = [n for n in names() if (n in a.case) or (load(n)["skill"] in a.skill) or not (a.case or a.skill)]
        prepare(run, picked, a.repeat, a.skills.resolve())
    elif a.step == "judge":
        judge(run)
    elif a.step == "score":
        score(run)
    else:
        save(run, a.note)


if __name__ == "__main__":
    main()
