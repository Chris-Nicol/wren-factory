#!/usr/bin/env python3
"""Finds changes to `main` and `next` that went round the rules: pushed
straight there, force-pushed, deleted, or merged into an app's `main` past its
Release. Reads GitHub's own push history, which private repos have on GitHub
Free, where branch rules don't exist. `sweep.py` runs it for every repo.
"""
import datetime as dt

import health

LOOK_BACK_HOURS = 48
ACTIONS = "github-actions[bot]"
FINE = {"pr_merge", "merge_queue_merge", "branch_creation"}
ZERO = "0" * 40


def released(at, runs, director):
    """Whether a Release the director started was running at that moment."""
    return any(r["triggering_actor"]["login"].lower() == director.lower()
               and r["path"].split("@")[0] == ".github/workflows/release.yml"
               and health.parse(r["created_at"]) <= at
               and (r["status"] != "completed" or at <= health.parse(r["updated_at"]))
               for r in runs)


def stray(repo, director, since, get):
    """[(key, line)] for one repo's strays after `since`. A repo with no `next`
    ships from `main`, so a PR into its `main` is the normal way in."""
    def history(branch):
        rows = get(f"repos/{repo}/activity?ref=refs/heads/{branch}&per_page=100")
        if len(rows) == 100 and health.parse(rows[-1]["timestamp"]) > since:
            raise RuntimeError(f"{repo} {branch}: more pushes than one page holds")
        return rows

    pushed = {b: history(b) for b in ("main", "next")}
    # Before `next` existed, a PR into `main` was the normal way in.
    born = min((health.parse(x["timestamp"]) for x in pushed["next"]), default=None)
    runs, out = None, []
    for branch, rows in pushed.items():
        for x in rows:
            at, kind = health.parse(x["timestamp"]), x["activity_type"]
            if at <= since:
                continue
            who = (x.get("actor") or {}).get("login") or "someone unknown"
            past_release = (branch == "main" and born is not None and born <= at
                            and kind in ("pr_merge", "merge_queue_merge"))
            if kind in FINE and not past_release:
                continue
            if kind == "push" and branch == "main" and pushed["next"] and who == ACTIONS:
                if runs is None:
                    runs = get(f"repos/{repo}/actions/runs?event=workflow_dispatch&per_page=100")["workflow_runs"]
                if released(at, runs, director):
                    continue
            what = {"push": "pushed straight to", "force_push": "force-pushed", "branch_deletion": "deleted"}.get(
                kind, "merged a PR past Release into" if past_release else f"did a {kind} on")
            link = f"https://github.com/{repo}/" + (
                f"commit/{x['before']}" if x["after"] == ZERO else f"compare/{x['before'][:12]}...{x['after'][:12]}")
            out.append((f"push {repo} {x['id']}",
                        f"{repo.split('/')[-1]}: {who} {what} {branch} at {health.iso(at)} {link}"))
    return out


def since(last_sweep, now):
    """Far enough back to miss nothing if sweeps stopped for a while."""
    floor = now - dt.timedelta(hours=LOOK_BACK_HOURS)
    return min(floor, health.parse(last_sweep)) if last_sweep else floor
