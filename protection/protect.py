#!/usr/bin/env python3
"""Compares a repo's GitHub rulesets with the files in protection/rules, and
applies them only when told to.

  protect.py kit OWNER/REPO [--apply]           this repo: main, and the v* tags
  protect.py app OWNER/REPO [--only next|main] [--apply]    an app: next, and main

Without --apply it only reads. It touches rulesets by the names in the rule
files and leaves any other alone. It refuses to apply a rule that would lock
the factory out: a required check that didn't run on the last merged PR, or
an app's main before its live Release can get through.

An app's required checks for next are `app` and `gate / gate`. An app with
more lists them all in its .github/factory.yml, on next:

  protect:
    checks: [app, db, functions, smoke, "gate / gate"]

Needs gh, signed in as an admin of the repo, and yq.
Exit codes: 0 all in place, 1 something differs, 2 refused or unreadable.
"""
import argparse
import base64
import json
import pathlib
import re
import subprocess
import sys

RULES = pathlib.Path(__file__).parent / "rules"
FILES = {"kit": {"main": "kit-main", "tags": "kit-tags"}, "app": {"next": "app-next", "main": "app-main"}}
ACTIONS = 15368  # GitHub Actions' app id


class Refused(Exception):
    pass


class NotFound(Exception):
    pass


def gh(path, method="GET", body=None):
    cmd = ["gh", "api", "-X", method, path] + (["--input", "-"] if body is not None else [])
    r = subprocess.run(cmd, input=json.dumps(body) if body is not None else None, capture_output=True, text=True)
    if r.returncode:
        if "Upgrade to GitHub Pro" in r.stdout + r.stderr:
            raise Refused("private repo on GitHub Free: rules need GitHub Pro")
        if "HTTP 404" in r.stderr:
            raise NotFound(path)
        raise Refused(f"gh api {method} {path}: {(r.stdout + r.stderr).strip()[:400]}")
    return json.loads(r.stdout) if r.stdout.strip() else None


def text_of(repo, path, ref, api):
    return base64.b64decode(api(f"repos/{repo}/contents/{path}?ref={ref}")["content"]).decode()


def yq(expression, text):
    """Runs either tool called yq: v4 (GitHub's runners) or the Python one (Debian and Ubuntu)."""
    v4 = "mikefarah" in subprocess.run(["yq", "--version"], capture_output=True, text=True).stdout
    cmd = ["yq", "e", "-o=json", expression, "-"] if v4 else ["yq", expression]
    r = subprocess.run(cmd, input=text, capture_output=True, text=True)
    if r.returncode:
        raise Refused(f"yq: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout)


def required(rule):
    """The names of the checks a ruleset requires."""
    return [c["context"] for r in rule["rules"] if r["type"] == "required_status_checks"
            for c in r["parameters"]["required_status_checks"]]


def wanted(kind, part, repo, api):
    rule = json.loads((RULES / f"{FILES[kind][part]}.json").read_text())
    if (kind, part) == ("app", "next"):
        try:
            checks = yq(".protect.checks // []", text_of(repo, ".github/factory.yml", "next", api))
        except NotFound:
            raise Refused("no .github/factory.yml on next: not a factory app")
        if checks:
            for r in rule["rules"]:
                if r["type"] == "required_status_checks":
                    r["parameters"]["required_status_checks"] = [
                        {"context": c, "integration_id": ACTIONS} for c in checks]
    return rule


def differences(want, have):
    """What GitHub has that isn't as the file says. Settings GitHub adds of its
    own are ignored; an extra rule or an extra bypass is not."""
    out = []
    for key in ("target", "enforcement", "conditions"):
        if have.get(key) != want[key]:
            out.append(f"{key} is {json.dumps(have.get(key))}, not {json.dumps(want[key])}")
    if "bypass_actors" not in have:
        out.append("the bypass list can't be read: sign in as an admin")
    elif have["bypass_actors"] != want["bypass_actors"]:
        out.append(f"the bypass list is {json.dumps(have['bypass_actors'])}")
    mine, theirs = ({r["type"]: r.get("parameters") or {} for r in x["rules"]} for x in (want, have))
    out += [f"rule {t} is missing" for t in mine.keys() - theirs.keys()]
    out += [f"rule {t} isn't in the file" for t in theirs.keys() - mine.keys()]
    for t in mine.keys() & theirs.keys():
        for k, v in mine[t].items():
            w = theirs[t].get(k)
            if k == "required_status_checks":
                v, w = (sorted((c["context"], c.get("integration_id")) for c in x or []) for x in (v, w))
            if v != w:
                out.append(f"{t}: {k} is {json.dumps(w)}, not {json.dumps(v)}")
    return sorted(out)


def check_ran(repo, branch, contexts, api):
    """Refuses a required check the last PR merged into the branch didn't have."""
    prs = api(f"repos/{repo}/pulls?state=closed&base={branch}&sort=updated&direction=desc&per_page=50")
    merged = sorted((p for p in prs if p["merged_at"]), key=lambda p: p["merged_at"])
    if not merged:
        raise Refused(f"no PR has merged into {branch} yet, so its checks can't be confirmed")
    pr = merged[-1]
    runs = api(f"repos/{repo}/commits/{pr['head']['sha']}/check-runs?per_page=100")["check_runs"]
    ran = {r["name"] for r in runs if r["app"]["id"] == ACTIONS}
    missing = [c for c in contexts if c not in ran]
    if missing:
        raise Refused(f"{', '.join(missing)} didn't run on PR {pr['number']}, the last merged into {branch}: "
                      "requiring it would block every merge")


def release_ready(repo, api):
    """Refuses to protect main until the app's live Release can set the status it asks for."""
    try:
        jobs = yq(".jobs", text_of(repo, ".github/workflows/release.yml", "main", api))
    except NotFound:
        raise Refused("no release.yml on main")
    ship = next((j for j in jobs.values() if "/release-ship.yml@" in j.get("uses", "")), None)
    if not ship:
        raise Refused("release.yml on main doesn't call the kit's release-ship.yml")
    if (ship.get("permissions") or {}).get("statuses") != "write":
        raise Refused("Release would be locked out: its ship job on main needs `statuses: write`")
    kit, path, tag = re.fullmatch(r"([^/]+/[^/]+)/(.+)@(.+)", ship["uses"]).groups()
    if "/statuses/" not in text_of(kit, path, tag, api):
        raise Refused(f"Release would be locked out: kit {tag} doesn't set the release status")


def run(kind, repo, parts, apply, api=gh, say=print):
    """Compares, and with apply writes, each part. Returns the exit code."""
    code = 0
    for part in parts:
        try:
            listed = {r["name"]: r["id"] for r in api(f"repos/{repo}/rulesets?includes_parents=false&per_page=100")}
            want = wanted(kind, part, repo, api)
            name = want["name"]
            have = api(f"repos/{repo}/rulesets/{listed[name]}") if name in listed else None
            diff = differences(want, have) if have else ["not there yet"]
            if not diff:
                say(f"OK      {repo} \"{name}\"")
                continue
            say(f"DIFFERS {repo} \"{name}\": " + "; ".join(diff))
            code = max(code, 1)
            if (kind, part) == ("app", "main"):
                release_ready(repo, api)
            elif required(want):
                check_ran(repo, "next" if kind == "app" else "main", required(want), api)
            if not apply:
                say(f"        would {'update' if have else 'create'} it: rules "
                    + ", ".join(r["type"] for r in want["rules"])
                    + (f"; checks {', '.join(required(want))}" if required(want) else ""))
                continue
            made = (api(f"repos/{repo}/rulesets/{have['id']}", "PUT", want) if have
                    else api(f"repos/{repo}/rulesets", "POST", want))
            left = differences(want, api(f"repos/{repo}/rulesets/{made['id']}"))
            if left:
                raise Refused("applied, but GitHub now shows: " + "; ".join(left))
            say(f"APPLIED {repo} \"{name}\"")
        except (Refused, NotFound) as e:
            say(f"REFUSED {repo} {part}: {e if isinstance(e, Refused) else 'not found: ' + str(e)}")
            code = 2
    if apply and code == 1:
        code = 0
    return code


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("kind", choices=FILES)
    p.add_argument("repo")
    p.add_argument("--only", choices=["main", "next", "tags"])
    p.add_argument("--apply", action="store_true")
    a = p.parse_args()
    parts = [a.only] if a.only else list(FILES[a.kind])
    if a.only and a.only not in FILES[a.kind]:
        p.error(f"{a.kind} has no {a.only} rules")
    code = run(a.kind, a.repo, parts, a.apply)
    if not a.apply:
        print("Dry run: nothing was changed.")
    return code


if __name__ == "__main__":
    sys.exit(main())
