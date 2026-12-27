#!/usr/bin/env python3
"""Builds the factory health page's data, and keeps Wren's own running log.

  health.py snapshot --state state.json --health health.json --director LOGIN --out now.json
  health.py wake     --health health.json --kind sweep [--acted]
  health.py cost     --health health.json --session ID --total 17.09 --context 146000 [--sweep 0.26]
  health.py usage    --health health.json --repo OWNER/REPO --from usage.json
  health.py advice   --health health.json --key KEY --mark drafted [--url URL]

`snapshot` reads GitHub through `gh api` and writes one JSON document for the
page's database (`health/now`). It also reads costs.json and metrics.json
beside the state file, for each app's page and the cost advice. The others
write to health.json.
templates/health/SCHEMA.md in the wren-factory repo is the contract.
"""
import argparse
import base64
import datetime as dt
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

import apps
import blockers
import savings

STAGES = ["idea", "defining", "ready", "building", "review"]
KINDS = ["sweep", "quick check", "pr event", "handover", "reply", "other"]
LONDON = ZoneInfo("Europe/London")
KEEP_DAYS = 35
STUCK_READY_MINUTES = 60
STUCK_MERGE_MINUTES = 30
FAILED_RUN_HOURS = 24
PARENT_REVIEW = "Yours to review and close"
WARN_DAYS = 31
# Changes that reach nobody until something else ships with them.
HOUSEKEEPING = re.compile(r"^(\.github/|docs/)|\.md$")
RED = {"failure", "timed_out", "cancelled", "action_required", "startup_failure"}


def now_utc():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def iso(t):
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


class NotFound(Exception):
    pass


def gh(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if r.returncode:
        if "HTTP 404" in r.stderr:
            raise NotFound(path)
        raise RuntimeError(f"gh api {path}: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout)


def pages(path, get=gh):
    out, n = [], 1
    while True:
        page = get(f"{path}{'&' if '?' in path else '?'}per_page=100&page={n}")
        out += page
        if len(page) < 100:
            return out
        n += 1


def load(path, default):
    if not os.path.exists(path):
        return default
    with open(path) as f:
        return json.load(f)


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


# --- GitHub to page rows ---------------------------------------------------

def label_names(x):
    return [l["name"] for l in x.get("labels", [])]


def stage_of(labels):
    found = [s for s in STAGES if f"stage: {s}" in labels]
    return found[-1] if found else ""


def labelled_at(events, label):
    """When the label was last added, or None."""
    times = [e["created_at"] for e in events
             if e.get("event") == "labeled" and (e.get("label") or {}).get("name") == label]
    return max(times) if times else None


def ci_of(runs):
    """('green' | 'red' | 'running' | 'none', when the last check finished)."""
    latest = {}
    for r in runs:
        if r["name"] not in latest or r["id"] > latest[r["name"]]["id"]:
            latest[r["name"]] = r
    runs = list(latest.values())
    if not runs:
        return "none", None
    done = max((r["completed_at"] for r in runs if r.get("completed_at")), default=None)
    if any(r.get("conclusion") in RED for r in runs):
        return "red", done
    if any(r["status"] != "completed" for r in runs):
        return "running", done
    return "green", done


def app_settings(repo, get):
    """(medium PRs merge themselves, the pre-ask reviewer is on, the app's name, its
    question label or ""), from factory.yml on next."""
    try:
        f = get(f"repos/{repo}/contents/.github/factory.yml?ref=next")
    except NotFound:
        return False, False, "", ""
    text = base64.b64decode(f["content"]).decode()
    review = re.search(r"^review:[^\n]*\n((?:[ #][^\n]*\n?|\n)*)", text, re.M)
    name = re.search(r"^app:\s*([^#\n]+)", text, re.M)
    label = re.search(r"^needs_label:\s*([^#\n]+)", text, re.M)
    return (bool(re.search(r"^\s+self_merge:\s*medium\b", text, re.M)),
            bool(review and re.search(r"^\s+serve:\s*\S", review.group(1), re.M)),
            name.group(1).strip().strip("'\"") if name else "",
            label.group(1).strip().strip("'\"") if label else "needs-director")


# The kit's one closing pattern, as in kit/closes.sh.
CLOSES = r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?\s+#"


def closed_by(text):
    """The issues a PR's body closes."""
    return {int(n) for n in re.findall(CLOSES + r"(\d+)", text or "", re.I)}


def review_of(comments, sha):
    """The pre-ask reviewer's word on this head: ready, fixed or asks, "unfinished", or None if it hasn't spoken."""
    mine = [c["body"] for c in comments
            if c["user"]["login"] == "github-actions[bot]" and c["body"].startswith("<!-- wren-review -->")]
    if not mine:
        return None
    # Only the stamp on the second line counts, as in kit/review-read.sh: the rest is the reviewer's prose.
    said = re.fullmatch(r"<!-- wren-review-verdict: (ready|fixed|asks) ([0-9a-f]+) -->", (mine[-1].split("\n") + [""])[1])
    if said:
        return said.group(1) if sha.startswith(said.group(2)) else None
    return "unfinished"


def workflow(run):
    """A run's workflow. An app with a test site calls its Release "Release (live)"."""
    return run["name"].removesuffix(" (live)")


def failed_runs(runs, open_titles, now):
    """The latest Build of each issue, and the latest Release and Deploy, if it failed today."""
    latest = {}
    for r in runs:
        if workflow(r) not in ("Build", "Release", "Deploy") or r.get("conclusion") == "skipped":
            continue
        key = (workflow(r), r["display_title"] if r["name"] == "Build" else "")
        if key not in latest or r["id"] > latest[key]["id"]:
            latest[key] = r
    return [r for (name, title), r in latest.items()
            if r["status"] == "completed" and r["conclusion"] in RED - {"cancelled"}
            and now - parse(r["updated_at"]) <= dt.timedelta(hours=FAILED_RUN_HOURS)
            and (name != "Build" or title in open_titles)]


def repo_rows(repo, director, needs, now, get=gh, facts=None):
    """One repo's queue, and what in it is waiting or stuck. `facts`, a dict,
    also collects what blockers.py needs to follow this repo's blockers.
    `needs` is the question label for a repo with no factory.yml; an app's own
    needs_label wins."""
    waiting, stuck, queue = [], [], []
    raw = pages(f"repos/{repo}/issues?state=open", get)
    medium, reviewed, app_name, own_label = app_settings(repo, get)
    needs = own_label or needs
    asked = {x["number"] for x in raw if "pull_request" not in x and needs in label_names(x)}

    def row(x, why, since, **more):
        return {"repo": repo, "number": x["number"], "title": x["title"],
                "url": x["html_url"], "why": why, "since": since, **more}

    pr_heads, open_prs, seen_prs = [], 0, []
    for x in raw:
        if "pull_request" not in x:
            continue
        pr = get(f"repos/{repo}/pulls/{x['number']}")
        labels = label_names(x)
        trusted = (pr["user"]["login"].lower() in (director.lower(), "claude[bot]")
                   and (pr["head"].get("repo") or {}).get("full_name", "").lower() == repo.lower())
        if pr.get("draft") or not trusted:
            continue
        open_prs += 1
        pr_heads.append((pr.get("body") or "") + " " + pr["title"])
        ci, done = ci_of(get(f"repos/{repo}/commits/{pr['head']['sha']}/check-runs?per_page=100")["check_runs"])
        held = "tests changed" in labels or "settings changed" in labels
        bump = re.search(r"(^|/)kit-v\d", pr["head"]["ref"])
        # The same holds as kit/merge-check.sh: a question on the PR or on an
        # issue it closes stops a small PR and a kit bump too.
        question = needs in labels or bool(closed_by(pr.get("body")) & asked)
        merges_itself = not held and not question and (
            "small" in labels or bool(bump) or medium and ("size: small" in labels or "size: medium" in labels))
        # A medium or big PR isn't the director's to look at until the reviewer has spoken on this head.
        review = "ready"
        if reviewed and not bump and "size: small" not in labels and ci == "green" and needs not in labels:
            review = review_of(pages(f"repos/{repo}/issues/{x['number']}/comments", get), pr["head"]["sha"])
        before = len(waiting), len(stuck)
        if ci == "red":
            stuck.append(row(x, "Checks are failing", done))
        elif needs in labels:
            asked = labelled_at(pages(f"repos/{repo}/issues/{x['number']}/events", get), needs)
            waiting.append(row(x, "Needs your answer", asked or x["created_at"], counts=True))
        elif review == "unfinished":
            stuck.append(row(x, "Nobody has reviewed it: the review didn't finish, so rerun it", done))
        elif review is None:
            if now - parse(done) > dt.timedelta(minutes=STUCK_MERGE_MINUTES):
                stuck.append(row(x, "Nobody has reviewed it: no review has started on this commit", done))
        elif review == "asks":
            waiting.append(row(x, "Answer the reviewer's question on its issue", done, counts=False))
        elif question:
            pass  # Its issue's row is the ask.
        elif not merges_itself and ci != "running":
            why = ("No checks have run" if ci == "none" else
                   "Sign off and merge" if "size: big" in labels else "Ready to merge")
            waiting.append(row(x, why, max(done or "", x["created_at"]), counts=True))
        elif merges_itself and ci == "green" and now - parse(done) > dt.timedelta(minutes=STUCK_MERGE_MINUTES):
            stuck.append(row(x, "Green, but it hasn't merged itself", done))
        mine = waiting[before[0]:] + stuck[before[1]:]
        seen_prs.append({"number": x["number"], "title": x["title"], "text": pr_heads[-1], "labels": labels,
                         "sha": pr["head"]["sha"], "ci": ci, "why": mine[0]["why"] if mine else "",
                         "state": "waiting" if len(waiting) > before[0] else "stuck" if mine else "moving"})

    for x in raw:
        if "pull_request" in x or x["user"]["login"].lower() != director.lower():
            continue
        labels = label_names(x)
        stage = stage_of(labels)
        parent = "roadmap" in labels
        since = x["created_at"]
        if stage not in ("", "idea") or needs in labels:
            events = pages(f"repos/{repo}/issues/{x['number']}/events", get)
            since = labelled_at(events, f"stage: {stage}") or since
            if needs in labels:
                waiting.append(row(x, "Needs your answer", labelled_at(events, needs) or since, counts=True))
            elif parent and stage == "review" and not any(
                    x["number"] in closed_by(h) for h in pr_heads):
                # With a PR open that closes it, the PR is the ask.
                waiting.append(row(x, PARENT_REVIEW, since, counts=False))
        has_pr = any(re.search(rf"#{x['number']}\b", h) for h in pr_heads)
        if stage == "ready" and not parent and not has_pr and needs not in labels:
            if now - parse(since) > dt.timedelta(minutes=STUCK_READY_MINUTES):
                stuck.append(row(x, "Ready, but no pull request yet", since))
        queue.append({"number": x["number"], "title": x["title"], "url": x["html_url"],
                      "stage": stage, "since": since, "parent": parent,
                      "lane": next((l[6:] for l in labels if l.startswith("lane: ")), ""),
                      "needs": needs in labels})

    runs = get(f"repos/{repo}/actions/runs?per_page=100")["workflow_runs"]
    for r in failed_runs(runs, {q["title"] for q in queue if q["stage"] in ("ready", "building")}, now):
        what = f"{r['name']} failed" + (f": {r['display_title']}" if r["name"] == "Build" else "")
        stuck.append({"repo": repo, "number": None, "title": what, "url": r["html_url"],
                      "why": "The run failed", "since": r["updated_at"]})
    if facts is not None:
        try:
            closed = get(f"repos/{repo}/pulls?state=closed&base=next&sort=updated&direction=desc&per_page=100")
        except NotFound:
            closed = []
        facts[repo.lower()] = {
            "name": repo, "prs": seen_prs, "needs": needs,
            "issues": {x["number"]: x for x in raw if "pull_request" not in x},
            "merged": [(p.get("body") or "") + " " + p["title"] for p in closed if p.get("merged_at")],
            "releasing": any(workflow(r) == "Release" and r["status"] != "completed" for r in runs)}

    # A release waits on the director once nothing else is in review.
    ahead, release = 0, "none"
    try:
        cmp = get(f"repos/{repo}/compare/main...next")
        ahead = cmp["ahead_by"]
        files = [f["filename"] for f in cmp.get("files", [])]
        if ahead:
            release = "housekeeping" if all(HOUSEKEEPING.search(f) for f in files) else "due"
        if release == "due" and open_prs:
            release = "held"
        if release == "due":
            first = min(c["commit"]["committer"]["date"] for c in cmp["commits"])
            changes = f"{ahead} commit{'' if ahead == 1 else 's'} on next"
            waiting.append({"repo": repo, "number": None, "title": f"Release: {changes}",
                            "url": f"https://github.com/{repo}/actions/workflows/release.yml",
                            "why": "Run the release", "since": first, "counts": False})
    except NotFound:
        pass  # no next branch: this repo has no releases
    order = {s: i for i, s in enumerate(reversed(STAGES))}
    queue.sort(key=lambda q: (order.get(q["stage"], 9), q["since"]))
    return {"repo": repo, "name": app_name, "queue": queue, "ahead": ahead, "release": release}, waiting, stuck


# --- Wren's own running cost -----------------------------------------------

def usage_summary(health, now, days=7):
    """Wakes and list-price cost per London day, newest last."""
    today = now.astimezone(LONDON).date()
    span = [today - dt.timedelta(days=i) for i in reversed(range(days))]
    rows = {d.isoformat(): {"date": d.isoformat(), "kinds": {}, "idle": 0, "cost": None,
                              "context": None, "sweep": None} for d in span}
    for w in health.get("wakes", []):
        r = rows.get(parse(w["at"]).astimezone(LONDON).date().isoformat())
        if r:
            r["kinds"][w["kind"]] = r["kinds"].get(w["kind"], 0) + 1
            r["idle"] += 0 if w.get("acted") else 1
    # Readings are running totals per thread, so a day's cost is the rise since the last one.
    last = {}
    threads = {}
    for c in sorted(health.get("costs", []), key=lambda c: c["at"]):
        rise = c["total_usd"] - last.get(c["session"], 0)
        rise = c["total_usd"] if rise < 0 else rise
        last[c["session"]] = c["total_usd"]
        r = rows.get(parse(c["at"]).astimezone(LONDON).date().isoformat())
        if r:
            r["cost"] = round((r["cost"] or 0) + rise, 2)
            r["context"] = c["context"]
            r["sweep"] = c.get("sweep", r["sweep"])
        t = threads.setdefault(c["session"], {"from": c["at"], "context_start": c["context"]})
        t.update(to=c["at"], context_end=c["context"], total_usd=c["total_usd"])
    recent = sorted(threads.values(), key=lambda t: t["to"])[-2:]
    return {"days": list(rows.values()), "threads": recent}


def secret_rows(health, now):
    today = now.astimezone(LONDON).date()
    out = []
    for s in health.get("secrets", []):
        left = (dt.date.fromisoformat(s["expires"]) - today).days if s.get("expires") else None
        out.append({"name": s["name"], "repo": s["repo"], "expires": s.get("expires"),
                    "estimate": bool(s.get("estimate")), "note": s.get("note", ""),
                    "days_left": left, "warn": left is not None and left <= WARN_DAYS})
    return sorted(out, key=lambda s: (s["expires"] or "9999", s["name"], s["repo"]))


# --- Commands --------------------------------------------------------------

def blocked_why(b):
    """One line for the page: the step that clears it, and what it queues behind."""
    behind = f" (behind {', '.join(b['behind'])})" if b["behind"] else ""
    return "Blocked. " + "; ".join(b["steps"]) + behind


def snapshot(state, health, director, needs, now, get=gh, extra=(), detail=None, ledger=None, crew=None):
    """The page's document. `detail`, a dict, also collects what sweep.py reports.
    `ledger` and `crew` are costs.json and metrics.json, for the app pages and the advice."""
    names = sorted({*state.get("repos", {}), *state.get("roadmaps", {}), *extra}, key=str.lower)
    repos, waiting, stuck, failed, facts = [], [], [], [], {}

    def read(name):
        mine = {}
        try:
            return name, repo_rows(name, director, needs, now, get, mine), mine
        except (RuntimeError, NotFound) as e:
            print(f"{name}: {e}", file=sys.stderr)
            return name, None, {}

    with ThreadPoolExecutor(4) as pool:
        for name, rows, mine in pool.map(read, names):
            if rows is None:
                failed.append(name)
                continue
            repos.append(rows[0])
            waiting += rows[1]
            stuck += rows[2]
            facts.update(mine)

    try:
        blocked, startable, idle = blockers.Finder(facts, director, needs, get).run()
    except (RuntimeError, NotFound) as e:
        # Never pass off a failed read as nothing being blocked.
        print(f"blockers: {e}", file=sys.stderr)
        failed.append("blockers")
        blocked, startable, idle = [], [], []
    since = {(r["repo"], q["number"]): q["since"] for r in repos for q in r["queue"]}
    for b in blocked:
        b["since"] = since.get((b["repo"], b["number"]), iso(now))
        # Behind a build, or one the orchestrator is about to start, it is only queued.
        if b["who"] == blockers.DIRECTOR:
            stuck.append({k: b[k] for k in ("repo", "number", "title", "url", "since")} | {"why": blocked_why(b)})
    if detail is not None:
        detail.update(facts=facts, blocked=blocked, startable=startable, idle=idle)
    pages_by_repo = {r["repo"]: apps.page(r["repo"], r.pop("name"), ledger or {}, crew or {}, state, health, now)
                     for r in repos}
    waiting.sort(key=lambda w: w["since"])
    stuck.sort(key=lambda w: w["since"] or "")
    return {"generated_at": iso(now), "repos": repos, "waiting": waiting, "stuck": stuck,
            "failed": failed,
            "building": sum(q["stage"] == "building" for r in repos for q in r["queue"]),
            "secrets": secret_rows(health, now), "usage": usage_summary(health, now),
            "metrics": state.get("metrics"), "costs": state.get("costs"), "apps": pages_by_repo,
            "savings": saving_rows(ledger, state, health, now, lambda r: (pages_by_repo.get(r) or {}).get("name") or r.split("/")[-1])}


def saving_rows(ledger, state, health, now, name):
    """Where the build minutes went, what would bring costs down, and when a limit runs out."""
    if not ledger:
        return None
    return {"where": savings.where(savings.recent(ledger.get("runs", {}), now)),
            "advice": savings.advice(ledger, health, now, name),
            "outlook": savings.outlook(ledger, state.get("costs") or {}, now)}


def beside(state_path, name):
    """A file the other scripts keep next to the state file."""
    return load(os.path.join(os.path.dirname(os.path.abspath(state_path)), name), {})


def usage_doc(given, now):
    """The part of an app's usage the page shows. Counts and labels only."""
    rows = [{"label": str(r["label"]), "now": int(r["now"]), "before": int(r["before"])} for r in given["rows"]]
    return {"at": iso(now), "rows": rows[:12], "note": str(given.get("note", ""))[:300], "alert": bool(given.get("alert"))}


def expiring(snap):
    return [f"Expiring: {x['name']} in {x['repo']}, {x['expires']} ({x['days_left']} days)\n"
            for x in snap["secrets"] if x["warn"]]


def trim(rows, now):
    return [r for r in rows if now - parse(r["at"]) <= dt.timedelta(days=KEEP_DAYS)]


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("--state", required=True)
    s.add_argument("--director", required=True)
    s.add_argument("--needs-label", default="needs-director",
                   help="the question label where a repo has no factory.yml; an app's needs_label wins")
    s.add_argument("--out", required=True)
    w = sub.add_parser("wake")
    w.add_argument("--kind", required=True, choices=KINDS)
    w.add_argument("--acted", action="store_true")
    c = sub.add_parser("cost")
    c.add_argument("--session", required=True)
    c.add_argument("--total", type=float, required=True)
    c.add_argument("--context", type=int, required=True)
    c.add_argument("--sweep", type=float, help="what one quiet sweep cost, if one could be read")
    u = sub.add_parser("usage")
    u.add_argument("--repo", required=True)
    u.add_argument("--from", dest="source", required=True, help="JSON: rows of label, now and before, a note, alert")
    v = sub.add_parser("advice")
    v.add_argument("--key", required=True)
    v.add_argument("--mark", required=True, choices=["drafted", "declined", "done", "open"])
    v.add_argument("--url", default="")
    for x in (s, w, c, u, v):
        x.add_argument("--health", required=True)
    a = p.parse_args()
    now, health = now_utc(), load(a.health, {})
    if a.cmd == "snapshot":
        snap = snapshot(load(a.state, {}), health, a.director, a.needs_label, now,
                        ledger=beside(a.state, "costs.json"), crew=beside(a.state, "metrics.json"))
        save(a.out, snap)
        capped = sum(x["counts"] for x in snap["waiting"])
        print(f"{snap['building']} building, {len(snap['waiting'])} waiting ({capped} count to the cap), "
              f"{len(snap['stuck'])} stuck. health/now version: {health.get('version')}")
        print(*expiring(snap), sep="", end="")
        return
    if a.cmd == "wake":
        rows = health.get("wakes", []) + [{"at": iso(now), "kind": a.kind, "acted": a.acted}]
        health["wakes"] = trim(rows, now)
    elif a.cmd == "usage":
        health.setdefault("app_usage", {})[a.repo] = usage_doc(load(a.source, {}), now)
    elif a.cmd == "advice":
        health.setdefault("advice", {})[a.key] = {"state": "" if a.mark == "open" else a.mark, "url": a.url, "at": iso(now)}
    else:
        reading = {"at": iso(now), "session": a.session, "total_usd": a.total, "context": a.context}
        if a.sweep is not None:
            reading["sweep"] = a.sweep
        health["costs"] = trim(health.get("costs", []) + [reading], now)
    save(a.health, health)


if __name__ == "__main__":
    main()
