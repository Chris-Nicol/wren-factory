#!/usr/bin/env python3
"""Checks a repo has what the factory needs, and writes the files it lacks.

  join.py check --repo OWNER/NAME [--ref BRANCH] [--kit OWNER/REPO]
  join.py write --repo OWNER/NAME --dir CLONE --app "My App" --director LOGIN \\
                --check "npm test" [--needs-label needs-director] [--kit OWNER/REPO]

`check` only reads, through `gh api`. Without --ref it looks where the factory
does: at `next`, or the default branch if there is no `next`. `write` puts the
missing files in a local clone from templates/join/ and changes nothing on
GitHub. It never overwrites a file; a CLAUDE.md that lacks some rules gets
those sections added at the end.

Exit code of `check`: 0 nothing missing, 1 something missing, 2 nothing
missing but something couldn't be read.
"""
import argparse
import base64
import pathlib
import re
import sys
from urllib.parse import quote

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "skills/orchestrate-factory"))
import health  # noqa: E402

TEMPLATES = ROOT / "templates/join"
KIT = "Chris-Nicol/wren-factory"
FACTORY, RULES, SPEC = ".github/factory.yml", "CLAUDE.md", "docs/specs/_template.md"
FLOWS = ".github/workflows"
OK, MISSING, UNREAD, NOTE = "ok", "missing", "unread", "note"

STAGES = ["idea", "defining", "ready", "building", "review", "shipped"]

# Label, colour, description. {needs} is the app's needs_label.
LABELS = [
    ("stage: idea", "c5def5", "Raised, not yet defined"),
    ("stage: defining", "bfd4f2", "Questions being asked and the spec written"),
    ("stage: ready", "0e8a16", "Spec agreed; starts the build loop"),
    ("stage: building", "fbca04", "The build loop is working on it"),
    ("stage: review", "d93f0b", "PR open"),
    ("stage: shipped", "5319e7", "Released to main"),
    ("{needs}", "e99695", "Waiting on the director"),
    ("small", "c2e0c6", "Agreed as small; merges itself if the gate agrees"),
    ("big", "b60205", "Agreed as big; waits for the director's sign-off"),
    ("roadmap", "0bbcb9", "Roadmap parent; the build loop skips it"),
    ("lane: fix", "ededed", "Small fix: short spec, no tap needed"),
    ("lane: feature", "1d76db", "Feature: grill, mock and the director's ready"),
    ("reviewed", "ededed", "Restarts the checks after a reviewer's fix"),
]
# The gate makes these itself on its first run.
GATE_LABELS = ["size: small", "size: medium", "size: big", "tests changed", "settings changed"]

# What a CLAUDE.md must say. Matched on the words, not the headings: each repo
# words its headings its own way. The key names the section in the template.
STATES = [
    ("stages", "the six stage labels", [rf"stage: {s}\b" for s in STAGES]),
    ("ready", "that `stage: ready` starts the build", [r"stage: ready[^\n]*start"]),
    ("specs", "where specs live and their template", [r"docs/specs/\{issue\}", r"docs/specs/_template\.md"]),
    ("release", "how a release ships `next` to `main`", [r"Release workflow", r"`main`[^\n]*`next`|`next`[^\n]*`main`"]),
    ("branches", "never to push to `main` or `next`", [r"[Nn]ever push to `?main`? or `?next"]),
    ("small", "what counts as small", [r"`small` label", r"at most \d+ files"]),
    ("tests", "how to run the tests", [r"(?m)^#+ .*[Tt]est"]),
    ("asking", "how to ask the director, with the label", [r"`{needs}`"]),
    ("kit", "that the kit's settings are in factory.yml", [r"factory\.yml"]),
]
SPEC_HEADINGS = ["Problem", "Outcome", "Acceptance criteria", "Out of scope", "Test plan", "Decisions", "Open questions"]

# What each kit workflow a job calls needs from that job.
GRANTS = {
    "build": {"contents": "write", "pull-requests": "write", "issues": "write", "id-token": "write"},
    "gate": {"contents": "read", "pull-requests": "write", "id-token": "write"},
    "automerge": {"contents": "write", "pull-requests": "write", "issues": "read", "id-token": "write"},
    "review": {"contents": "write", "pull-requests": "write", "issues": "write", "id-token": "write"},
    "release-check": {"contents": "read", "id-token": "write"},
    "release-ship": {"contents": "write", "issues": "write", "pull-requests": "read", "id-token": "write"},
}
TRIGGERS = {"build": "issues", "gate": "pull_request", "automerge": "pull_request", "review": "pull_request",
            "release-check": "workflow_dispatch", "release-ship": "workflow_dispatch"}
HOME = {"build": "build.yml", "gate": "ci.yml", "automerge": "ci.yml", "review": "ci.yml",
        "release-check": "release.yml", "release-ship": "release.yml"}
SECRET = "CLAUDE_CODE_OAUTH_TOKEN"


class Report:
    def __init__(self):
        self.rows = []

    def add(self, state, what, why="", fix=""):
        self.rows.append((state, what, why, fix))

    def having(self, state):
        return [r for r in self.rows if r[0] == state]


# --- Reading a repo ---------------------------------------------------------

class Remote:
    """A repo's files at one ref, on GitHub."""

    def __init__(self, repo, ref, get):
        self.repo, self.ref, self.get = repo, ref, get

    def read(self, path):
        try:
            f = self.get(f"repos/{self.repo}/contents/{path}?ref={quote(self.ref, safe='')}")
        except health.NotFound:
            return None
        return base64.b64decode(f["content"]).decode()

    def flows(self):
        try:
            listing = self.get(f"repos/{self.repo}/contents/{FLOWS}?ref={quote(self.ref, safe='')}")
        except health.NotFound:
            return []
        return [f["name"] for f in listing if re.search(r"\.ya?ml$", f["name"])]


class Local:
    """The same, in a clone."""

    def __init__(self, root):
        self.root = pathlib.Path(root)

    def read(self, path):
        p = self.root / path
        return p.read_text() if p.is_file() else None

    def flows(self):
        return sorted(p.name for p in (self.root / FLOWS).glob("*.y*ml"))


def parsed(text):
    """YAML as a dict, or None when it isn't one."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else None


def as_list(x):
    return [x] if isinstance(x, str) else list(x or [])


# --- The file checks --------------------------------------------------------

def check_settings(files, report):
    """factory.yml. Returns the settings, {} when there are none to use."""
    text = files.read(FACTORY)
    if text is None:
        report.add(MISSING, FACTORY, "the kit's workflows stop without it")
        return {}
    s = parsed(text)
    if s is None:
        report.add(MISSING, FACTORY, "it isn't valid YAML")
        return {}
    gate, build = s.get("gate") or {}, s.get("build") or {}
    gaps = []
    if not s.get("app"):
        gaps.append("`app` is empty")
    if gate.get("self_merge", "small") not in ("small", "medium"):
        gaps.append("`gate.self_merge` must be small or medium")
    judge = gate.get("changed_tests", "director")
    if judge not in ("director", "reviewer"):
        gaps.append("`gate.changed_tests` must be director or reviewer")
    elif judge == "reviewer" and (gate.get("self_merge") != "medium" or not (s.get("review") or {}).get("serve")):
        gaps.append("`gate.changed_tests: reviewer` needs `gate.self_merge: medium` and `review.serve`")
    if not build.get("check"):
        gaps.append("`build.check` is empty, and the build loop won't start without it")
    paths = gate.get("protected") or []
    try:
        for path in (FLOWS + "/ci.yml", RULES):
            if not any(re.match(p, path) for p in paths):
                gaps.append(f"`gate.protected` doesn't cover {path}")
    except re.error as e:
        gaps.append(f"`gate.protected` has a bad pattern: {e}")
    if build.get("node"):
        lock = str(pathlib.PurePosixPath(build.get("node_dir") or ".") / "package-lock.json")
        if files.read(lock) is None:
            gaps.append(f"`build.node` is set but there is no {lock}, which its npm cache needs")
    for g in gaps:
        report.add(MISSING, FACTORY, g)
    if not gaps:
        report.add(OK, FACTORY)
    return s


def kit_jobs(files, kit):
    """[(kit workflow, tag, file, job name, job, triggers, all the file's jobs)]"""
    out = []
    for name in files.flows():
        flow = parsed(files.read(f"{FLOWS}/{name}") or "")
        if not flow:
            continue
        on = flow.get("on", flow.get(True))  # YAML 1.1 reads a bare `on` as true
        on = {t: None for t in as_list(on)} if not isinstance(on, dict) else on
        jobs = flow.get("jobs") or {}
        for job_name, job in jobs.items():
            m = re.fullmatch(re.escape(kit) + r"/\.github/workflows/([\w-]+)\.ya?ml@(\S+)",
                             str((job or {}).get("uses", "")), re.I)
            if m:
                out.append((m.group(1), m.group(2), name, job_name, job,
                            on, flow.get("permissions"), jobs))
    return out


def job_gaps(kind, job, on, top, jobs, settings, kit):
    """What one job that calls the kit lacks."""
    gaps = []
    grants = job.get("permissions", top)
    medium = (settings.get("gate") or {}).get("self_merge") == "medium"
    if grants != "write-all":
        grants = grants if isinstance(grants, dict) else {}
        for scope, level in GRANTS[kind].items():
            has = grants.get(scope)
            if has != "write" and has != level:
                gaps.append(f"needs `{scope}: {level}`")
    if TRIGGERS[kind] not in on:
        gaps.append(f"its workflow doesn't run on `{TRIGGERS[kind]}`")
    elif kind == "build" and "labeled" not in as_list((on["issues"] or {}).get("types")):
        gaps.append("its workflow doesn't run on `issues: labeled`")
    secrets = job.get("secrets")
    if kind in ("build", "review") and secrets != "inherit" and SECRET not in (secrets or {}):
        gaps.append(f"doesn't pass {SECRET}")
    given, needs = job.get("with") or {}, as_list(job.get("needs"))
    if kind == "automerge":
        for key in ["small"] + (["merges", "size"] if medium else []):
            if key not in given:
                gaps.append(f"doesn't pass `{key}`")
        own = [n for n in needs if kit.lower() not in str((jobs.get(n) or {}).get("uses", "")).lower()]
        if not own:
            gaps.append("waits for none of the app's own checks")
        # `!cancelled()` runs the job even after a job it needs has failed.
        if "cancelled()" in str(job.get("if", "")):
            for n in needs:
                if "/gate.yml@" in str((jobs.get(n) or {}).get("uses", "")) and f"needs.{n}.result" not in job["if"]:
                    gaps.append(f"runs even when `{n}` failed: add `needs.{n}.result == 'success'` to its `if`")
        if (settings.get("review") or {}).get("serve"):
            reviews = [n for n, j in jobs.items() if "/review.yml@" in str((j or {}).get("uses", ""))]
            if reviews and not set(reviews) & set(needs):
                gaps.append("doesn't wait for the reviewer")
    if kind == "review" and "size" not in given:
        gaps.append("doesn't pass `size`")
    if kind == "release-ship":
        gaps += [f"doesn't pass `{k}`" for k in ("base", "head") if k not in given]
    return gaps


def check_flows(files, settings, latest, kit, report):
    jobs = kit_jobs(files, kit)
    wanted = [k for k in HOME if k != "review" or (settings.get("review") or {}).get("serve")]
    for kind in wanted:
        mine = [j for j in jobs if j[0] == kind]
        if not mine:
            report.add(MISSING, f"{FLOWS}/{HOME[kind]}", f"no job calls the kit's {kind}.yml")
            continue
        for _, _, name, job_name, job, on, top, siblings in mine:
            gaps = job_gaps(kind, job, on, top, siblings, settings, kit)
            for g in gaps:
                report.add(MISSING, f"{FLOWS}/{name}", f"job `{job_name}`: {g}")
            if not gaps:
                report.add(OK, f"{FLOWS}/{name}, job `{job_name}`")
    tags = sorted({j[1] for j in jobs})
    if len(tags) > 1:
        report.add(MISSING, FLOWS, f"kit pins disagree: {', '.join(tags)}")
    elif tags and latest and tags[0] != latest:
        report.add(NOTE, FLOWS, f"on kit {tags[0]}; {latest} is out (the sweep bumps it)")


def rules_missing(text, needs):
    """The keys of STATES a CLAUDE.md doesn't state."""
    return [key for key, _, patterns in STATES
            if not all(re.search(p.replace("{needs}", re.escape(needs)), text) for p in patterns)]


def check_rules(files, needs, report):
    text = files.read(RULES)
    if text is None:
        report.add(MISSING, RULES, "the skills and the build loop read every repo rule from it")
        return
    gone = rules_missing(text, needs)
    for key, says, _ in STATES:
        if key in gone:
            report.add(MISSING, RULES, f"doesn't state {says}")
    if not gone:
        report.add(OK, RULES)


def check_docs(files, report):
    spec = files.read(SPEC)
    if spec is None:
        report.add(MISSING, SPEC, "every spec is written from it")
    else:
        gone = [h for h in SPEC_HEADINGS if not re.search(rf"(?m)^## {re.escape(h)}\s*$", spec)]
        for h in gone:
            report.add(MISSING, SPEC, f"has no \"{h}\" section")
        if not gone:
            report.add(OK, SPEC)
    if files.read("README.md") is None:
        report.add(MISSING, "README.md", "the build loop reads it before anything else")
    else:
        report.add(OK, "README.md")
    for path in (".github/ISSUE_TEMPLATE/idea.yml", ".github/pull_request_template.md"):
        if files.read(path) is None:
            report.add(NOTE, path, "not there; useful, not required")


def check_files(files, kit, latest, report):
    settings = check_settings(files, report)
    needs = settings.get("needs_label") or "needs-director"
    check_flows(files, settings, latest, kit, report)
    check_rules(files, needs, report)
    check_docs(files, report)
    return settings


# --- What a PR can't hold ---------------------------------------------------

def quoted(s):
    return "'" + s.replace("'", "'\\''") + "'"


def check_setup(repo, info, needs, join_base, get, report):
    main = info["default_branch"]
    try:
        gap = get(f"repos/{repo}/compare/{main}...next")
        if gap["behind_by"]:
            report.add(MISSING, "branch `next`", f"{gap['behind_by']} commits behind {main}, so Release will refuse",
                       f"merge {main} into next with a PR")
        else:
            report.add(OK, "branch `next`")
    except health.NotFound:
        after = " (after the join PR has merged)" if join_base == main else ""
        report.add(MISSING, "branch `next`", "builds start from it" + after,
                   f"gh api repos/{repo}/git/refs -f ref=refs/heads/next "
                   f"-f sha=$(gh api repos/{repo}/commits/{main} --jq .sha)")

    have = {l["name"].lower() for l in health.pages(f"repos/{repo}/labels", get)}
    gone = [(n.format(needs=needs), c, d) for n, c, d in LABELS if n.format(needs=needs).lower() not in have]
    for name, colour, about in gone:
        report.add(MISSING, f"label `{name}`", "",
                   f"gh api repos/{repo}/labels -f name={quoted(name)} -f color={colour} -f description={quoted(about)}")
    if not gone:
        report.add(OK, "labels")
    gate = [n for n in GATE_LABELS if n not in have]
    if gate:
        report.add(NOTE, "labels", f"the gate makes {', '.join(gate)} on its first run")

    try:
        names = {s["name"] for s in get(f"repos/{repo}/actions/secrets?per_page=100")["secrets"]}
        if SECRET in names:
            report.add(OK, f"secret {SECRET}")
        else:
            report.add(MISSING, f"secret {SECRET}", "the build loop can't sign in without it",
                       f"https://github.com/{repo}/settings/secrets/actions/new")
    except (health.NotFound, RuntimeError):
        report.add(UNREAD, f"secret {SECRET}", "not readable from here; the director can see it",
                   f"https://github.com/{repo}/settings/secrets/actions")

    if "wren-factory" in info.get("topics", []):
        report.add(OK, "topic `wren-factory`")
    else:
        report.add(MISSING, "topic `wren-factory`", "add it last: the sweep watches the repo from then on",
                   f"https://github.com/{repo}")


def latest_kit(kit, get):
    try:
        return get(f"repos/{kit}/releases/latest")["tag_name"]
    except (health.NotFound, RuntimeError):
        return ""


def runs_from(files, kit):
    """The kit workflows that GitHub starts only from the default branch, and that it holds."""
    return {j[0] for j in kit_jobs(files, kit)} & {"build", "release-check", "release-ship"}


def check(repo, kit=KIT, ref=None, get=health.gh):
    """(report, the ref read, the branch a join PR goes into)"""
    info = get(f"repos/{repo}")
    main = info["default_branch"]
    try:
        get(f"repos/{repo}/branches/next")
        next_there = True
    except health.NotFound:
        next_there = False
    at = ref or ("next" if next_there else main)
    report = Report()
    files = Remote(repo, at, get)
    settings = check_files(files, kit, latest_kit(kit, get), report)
    live = runs_from(Remote(repo, main, get), kit)
    ready = live >= {"build", "release-check", "release-ship"}
    base = "next" if next_there and ready else main
    if not ready and at != main and runs_from(files, kit) - live:
        report.add(MISSING, f"Build and Release on `{main}`",
                   f"GitHub only starts them from the default branch, and they are only on `{at}`",
                   f"merge the join PR into {main}")
    check_setup(repo, info, settings.get("needs_label") or "needs-director", base, get, report)
    return report, at, base


def show(repo, report, at, base):
    lines = [f"{repo} at {at}"]
    for state, head in ((MISSING, "MISSING"), (UNREAD, "CAN'T READ"), (NOTE, "WORTH KNOWING")):
        rows = report.having(state)
        if rows:
            lines += ["", f"{head} ({len(rows)})"]
            for _, what, why, fix in rows:
                lines.append(f"- {what}" + (f": {why}" if why else ""))
                if fix:
                    lines.append(f"    {fix}")
    lines += ["", f"IN PLACE ({len(report.having(OK))})"] + [f"- {r[1]}" for r in report.having(OK)]
    if any(r[0] == MISSING and not r[3] for r in report.rows):
        lines += ["", f"The missing files go in one PR into {base}."]
    return "\n".join(lines)


# --- Writing the missing files ----------------------------------------------

def sections(template):
    """The template CLAUDE.md as {key: section}; the title is under ''."""
    parts = re.split(r"(?m)^<!-- states: ([\w ]+) -->\n", template)
    out = {"": parts[0]}
    for keys, body in zip(parts[1::2], parts[2::2]):
        out[keys] = body
    return out


def fill(text, values):
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], text)
    return text


def write(files, values, kit, templates=TEMPLATES):
    """Writes what's missing into a clone. Returns [(path, 'new' | 'added to')]."""
    done = []

    def put(path, text, how="new"):
        target = files.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        done.append((path, how))

    for src in sorted(p for p in templates.rglob("*") if p.is_file()):
        path = str(src.relative_to(templates))
        if path == RULES or files.read(path) is not None:
            continue
        # A repo may call the kit from a file of another name.
        kinds = {k for k, home in HOME.items() if path == f"{FLOWS}/{home}" and k != "review"}
        if kinds and kinds <= {j[0] for j in kit_jobs(files, kit)}:
            continue
        put(path, fill(src.read_text(), values))

    parts = sections((templates / RULES).read_text())
    text = files.read(RULES)
    if text is None:
        put(RULES, fill("".join(parts.values()), values))
    else:
        gone = set(rules_missing(text, values["needs"]))
        extra = [fill(body, values) for keys, body in parts.items() if gone & set(keys.split())]
        if extra:
            put(RULES, text.rstrip("\n") + "\n\n" + "".join(extra).rstrip("\n") + "\n", "added to")
    return done


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c, w = sub.add_parser("check"), sub.add_parser("write")
    for q in (c, w):
        q.add_argument("--repo", required=True)
        q.add_argument("--kit", default=KIT)
    c.add_argument("--ref")
    w.add_argument("--dir", required=True)
    w.add_argument("--app", required=True)
    w.add_argument("--director", required=True)
    w.add_argument("--check", required=True, help="the command that must pass before a PR")
    w.add_argument("--needs-label", default="needs-director")
    a = p.parse_args()

    if a.cmd == "check":
        report, at, base = check(a.repo, a.kit, a.ref)
        print(show(a.repo, report, at, base))
        sys.exit(1 if report.having(MISSING) else 2 if report.having(UNREAD) else 0)

    tag = latest_kit(a.kit, health.gh)
    if not tag:
        sys.exit(f"Couldn't read the latest release of {a.kit}.")
    values = {"app": a.app, "director": a.director, "check": a.check, "needs": a.needs_label, "kit": a.kit, "tag": tag}
    files = Local(a.dir)
    for path, how in write(files, values, a.kit):
        print(f"{how}: {path}")
    report = Report()
    check_files(files, a.kit, tag, report)
    for _, what, why, _ in report.having(MISSING):
        print(f"still to fix by hand: {what}: {why}")


if __name__ == "__main__":
    main()
