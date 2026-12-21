#!/usr/bin/env python3
"""Builds the factory health page's data, and keeps Wren's own running log.

  health.py snapshot --state state.json --health health.json --director LOGIN --out now.json
  health.py wake     --health health.json --kind sweep [--acted]
  health.py cost     --health health.json --session ID --total 17.09 --context 146000

`snapshot` reads GitHub through `gh api` and writes one JSON document for the
page's database (`health/now`). `wake` and `cost` append to health.json.
templates/health/SCHEMA.md in the wren-factory repo is the contract.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

STAGES = ["idea", "defining", "ready", "building", "review"]
KINDS = ["sweep", "quick check", "pr event", "handover", "reply", "other"]
LONDON = ZoneInfo("Europe/London")
KEEP_DAYS = 35
STUCK_READY_MINUTES = 60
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


def repo_rows(repo, director, needs, now, get=gh):
    """One repo's queue, and what in it is waiting or stuck."""
    waiting, stuck, queue = [], [], []
    raw = pages(f"repos/{repo}/issues?state=open", get)

    def row(x, why, since, **more):
        return {"repo": repo, "number": x["number"], "title": x["title"],
                "url": x["html_url"], "why": why, "since": since, **more}

    pr_heads, open_prs = [], 0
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
        merges_itself = (("small" in labels and "tests changed" not in labels)
                         or re.search(r"(^|/)kit-v\d", pr["head"]["ref"]))
        if ci == "red":
            stuck.append(row(x, "Checks are failing", done))
        elif needs in labels:
            asked = labelled_at(pages(f"repos/{repo}/issues/{x['number']}/events", get), needs)
            waiting.append(row(x, "Needs your answer", asked or x["created_at"], counts=True))
        elif not merges_itself and ci != "running":
            why = ("No checks have run" if ci == "none" else
                   "Sign off and merge" if "size: big" in labels else "Ready to merge")
            waiting.append(row(x, why, max(done or "", x["created_at"]), counts=True))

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
                    re.search(rf"\b(close[sd]?|fix(es|ed)?|resolve[sd]?) #{x['number']}\b", h, re.I) for h in pr_heads):
                # With a PR open that closes it, the PR is the ask.
                waiting.append(row(x, "Yours to review and close", since, counts=False))
        has_pr = any(re.search(rf"#{x['number']}\b", h) for h in pr_heads)
        if stage == "ready" and not parent and not has_pr and needs not in labels:
            if now - parse(since) > dt.timedelta(minutes=STUCK_READY_MINUTES):
                stuck.append(row(x, "Ready, but no pull request yet", since))
        queue.append({"number": x["number"], "title": x["title"], "url": x["html_url"],
                      "stage": stage, "since": since, "parent": parent,
                      "lane": next((l[6:] for l in labels if l.startswith("lane: ")), ""),
                      "needs": needs in labels})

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
    return {"repo": repo, "queue": queue, "ahead": ahead, "release": release}, waiting, stuck


# --- Wren's own running cost -----------------------------------------------

def usage_summary(health, now, days=7):
    """Wakes and list-price cost per London day, newest last."""
    today = now.astimezone(LONDON).date()
    span = [today - dt.timedelta(days=i) for i in reversed(range(days))]
    rows = {d.isoformat(): {"date": d.isoformat(), "kinds": {}, "idle": 0, "cost": None} for d in span}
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

def snapshot(state, health, director, needs, now, get=gh):
    names = sorted(set(state.get("repos", {})) | set(state.get("roadmaps", {})), key=str.lower)
    repos, waiting, stuck, failed = [], [], [], []
    for name in names:
        try:
            r, w, s = repo_rows(name, director, needs, now, get)
        except (RuntimeError, NotFound) as e:
            failed.append(name)
            print(f"{name}: {e}", file=sys.stderr)
            continue
        repos.append(r)
        waiting += w
        stuck += s
    waiting.sort(key=lambda w: w["since"])
    stuck.sort(key=lambda w: w["since"] or "")
    return {"generated_at": iso(now), "repos": repos, "waiting": waiting, "stuck": stuck,
            "failed": failed,
            "building": sum(q["stage"] == "building" for r in repos for q in r["queue"]),
            "secrets": secret_rows(health, now), "usage": usage_summary(health, now),
            "metrics": state.get("metrics"), "costs": state.get("costs")}


def trim(rows, now):
    return [r for r in rows if now - parse(r["at"]) <= dt.timedelta(days=KEEP_DAYS)]


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("--state", required=True)
    s.add_argument("--director", required=True)
    s.add_argument("--needs-label", default="needs-chris")
    s.add_argument("--out", required=True)
    w = sub.add_parser("wake")
    w.add_argument("--kind", required=True, choices=KINDS)
    w.add_argument("--acted", action="store_true")
    c = sub.add_parser("cost")
    c.add_argument("--session", required=True)
    c.add_argument("--total", type=float, required=True)
    c.add_argument("--context", type=int, required=True)
    for x in (s, w, c):
        x.add_argument("--health", required=True)
    a = p.parse_args()
    now, health = now_utc(), load(a.health, {})
    if a.cmd == "snapshot":
        snap = snapshot(load(a.state, {}), health, a.director, a.needs_label, now)
        save(a.out, snap)
        capped = sum(x["counts"] for x in snap["waiting"])
        print(f"{snap['building']} building, {len(snap['waiting'])} waiting ({capped} count to the cap), "
              f"{len(snap['stuck'])} stuck. health/now version: {health.get('version')}")
        for x in snap["secrets"]:
            if x["warn"]:
                print(f"Expiring: {x['name']} in {x['repo']}, {x['expires']} ({x['days_left']} days)")
        return
    if a.cmd == "wake":
        rows = health.get("wakes", []) + [{"at": iso(now), "kind": a.kind, "acted": a.acted}]
        health["wakes"] = trim(rows, now)
    else:
        rows = health.get("costs", []) + [{"at": iso(now), "session": a.session,
                                           "total_usd": a.total, "context": a.context}]
        health["costs"] = trim(rows, now)
    save(a.health, health)


if __name__ == "__main__":
    main()
