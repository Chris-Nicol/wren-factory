#!/usr/bin/env python3
"""Works out where the factory's money goes and what would bring it down.

Reads only what the other scripts already recorded: costs.sh's detail
(costs.json, with every job's length), the state file's `costs` summary and
health.json. No GitHub calls. health.py puts the answer on the health page.

Every saving is what the change would have saved on work already done, never a
forecast. Minutes and credits count against a monthly plan. Wren's own figures
are list prices, not a bill, so they are kept apart and sorted last.
"""
import calendar
import datetime as dt
import math
from collections import defaultdict

WINDOW_DAYS = 30
MIN_SHARE = 0.03          # leave out anything that saves under 3% of what was used
TOGETHER = 60             # seconds: jobs starting this close to a run's first ran side by side
SHORT = 120               # seconds: only jobs that usually take less than this are worth joining
LATEST_RUNS = 10          # a job not seen in this many runs of its workflow is gone
MINUTE_PRICE = 0.006      # US dollars, GitHub's standard Linux runner beyond the plan
KINDS = ["Checks", "Builds", "Reviews", "Releases", "Other"]


def parse(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def billed(seconds):
    return max(1, math.ceil(seconds / 60))


def repo_of(key):
    return key.rsplit("#", 1)[0]


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return 0 if not n else xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def names(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def recent(runs, now, days=WINDOW_DAYS):
    start = now - dt.timedelta(days=days)
    return {k: r for k, r in runs.items() if parse(r["at"]) > start}


def attempts(run):
    """A run's jobs as {name: [seconds]} with start offsets, one group per attempt."""
    out = defaultdict(list)
    for attempt, name, start, seconds in run.get("jobs") or []:
        out[attempt].append((name, start, seconds))
    return out.values()


def kind_of(workflow, job):
    if job.split(" / ")[0] == "review":
        return "Reviews"
    return {"CI": "Checks", "Build": "Builds", "Release": "Releases", "Deploy": "Releases"}.get(workflow.removesuffix(" (live)"), "Other")


def where(runs):
    """Billed minutes by kind of work, and how many minutes the jobs really ran."""
    kinds, ran, total = dict.fromkeys(KINDS, 0), 0, 0
    for r in runs.values():
        for _, name, _, seconds in r.get("jobs") or []:
            kinds[kind_of(r["workflow"], name)] += billed(seconds)
            total += billed(seconds)
            ran += seconds / 60
    return {"kinds": {k: v for k, v in kinds.items() if v}, "minutes": total, "ran": round(ran)}


# --- The rules. Each returns findings: key, unit, saves, title, why, catch, who ---

def joined(groups):
    """(minutes saved by running each group as one job, extra seconds each group would take)."""
    saved = sum(sum(billed(s) for s in g) - billed(sum(g)) for g in groups)
    return saved, median([sum(g) - max(g) for g in groups])


def merge_jobs(runs, app):
    """An app's own short jobs that start side by side, each rounded up to a minute."""
    by_flow = defaultdict(list)
    for k, r in runs.items():
        by_flow[repo_of(k), r["workflow"]].append(r)
    for (repo, flow), rs in sorted(by_flow.items()):
        rs.sort(key=lambda r: r["at"])
        alive = {j[1] for r in rs[-LATEST_RUNS:] for j in r.get("jobs") or []}
        seconds, runs_of = defaultdict(list), []
        for r in rs:
            for jobs in attempts(r):
                first = min(start for _, start, _ in jobs)
                # A job from a shared workflow ("caller / job") isn't the app's to join.
                side = {n: s for n, start, s in jobs if " / " not in n and start - first <= TOGETHER and n in alive}
                runs_of.append(side)
                for n, s in side.items():
                    seconds[n].append(s)
        # One that nearly always starts later, waiting on others, has few entries here.
        short = {n for n, s in seconds.items() if median(s) < SHORT and len(s) >= len(runs_of) / 3}
        groups = [[s for n, s in side.items() if n in short] for side in runs_of]
        groups = [g for g in groups if len(g) > 1]
        if len(short) < 2 or not groups:
            continue
        saves, slower = joined(groups)
        yield {"key": f"merge:{repo}:{flow}", "repo": repo, "unit": "minutes", "saves": saves,
               "title": f"Run {app(repo)}'s {len(short)} short {flow} jobs as one",
               "why": f"{names(sorted(short))} start side by side, and each is rounded up to a full minute.",
               "catch": f"The checks take about {max(1, round(slower / 60))} min longer to finish.",
               "who": "factory"}


def kit_jobs(runs):
    """Jobs inside one shared workflow call, such as a quick check before the real work."""
    groups, calls = [], set()
    for r in runs.values():
        for jobs in attempts(r):
            by_call = defaultdict(list)
            for n, _, s in jobs:
                if " / " in n:
                    by_call[n.split(" / ")[0]].append(s)
            for call, g in by_call.items():
                if len(g) > 1:
                    groups.append(g)
                    calls.add(call)
    if groups:
        yield {"key": "kit-jobs", "repo": None, "unit": "minutes", "saves": joined(groups)[0],
               "title": "Join the shared kit's quick checks to the job they guard",
               "why": f"In {names(sorted(calls))}, a check of a few seconds is a job of its own, billed as a minute.",
               "catch": "The check would run in a job that already holds the keys, so it needs care.",
               "who": "factory"}


def repeats(runs):
    """Runs cancelled because the same commit was checked again."""
    by_sha = defaultdict(list)
    for k, r in runs.items():
        if r.get("sha") and r["event"] == "pull_request":
            by_sha[repo_of(k), r["workflow"], r["sha"]].append(r)
    lost = [r for rs in by_sha.values() for r in sorted(rs, key=lambda r: r["at"])[:-1]
            if r.get("conclusion") == "cancelled" and r["minutes"]]
    if lost:
        yield {"key": "repeats", "repo": None, "unit": "minutes", "saves": sum(r["minutes"] for r in lost),
               "title": "Stop starting the same checks twice",
               "why": f"Opening a pull request and labelling it each start the checks. {len(lost)} runs were dropped part way for a second one on the same commit.",
               "catch": "The build loop would open its pull request as a draft, label it, then mark it ready.",
               "who": "factory"}


def releases(detail, now, app):
    """Live deploys beyond the first of a day."""
    start = (now - dt.timedelta(days=WINDOW_DAYS)).isoformat()
    for repo, rel in sorted(detail.get("releases", {}).items()):
        days = defaultdict(list)
        for r in rel:
            if r["credits"] and r["at"] > start:
                days[r["at"][:10]].append(r["credits"])
        saves = sum(sum(c[1:]) for c in days.values())
        if saves:
            count = sum(map(len, days.values()))
            yield {"key": f"releases:{repo}", "repo": repo, "unit": "credits", "saves": saves,
                   "title": f"Release {app(repo)} once a day at most",
                   "why": f"{count} live deploys on {len(days)} days. Each one costs the same however much it ships.",
                   "catch": "A finished change waits for that day's release. An urgent fix can still go alone.",
                   "who": "director"}


def thread_length(health, now):
    """Quiet sweeps made dear by a long thread."""
    week = now - dt.timedelta(days=7)
    read = [c for c in sorted(health.get("costs", []), key=lambda c: c["at"])
            if c.get("sweep") and parse(c["at"]) > week]
    idle = sum(1 for w in health.get("wakes", []) if not w.get("acted") and parse(w["at"]) > week)
    if len(read) < 2 or not idle:
        return
    best, last = min(read, key=lambda c: c["sweep"]), read[-1]
    if last["sweep"] < 2 * best["sweep"]:
        return
    k = lambda c: f"{round(c['context'] / 1000)}k"
    yield {"key": "thread-length", "repo": None, "unit": "usd_list",
           "saves": round(idle * (last["sweep"] - best["sweep"]), 2),
           "title": "Start Wren's thread afresh before it grows this long",
           "why": f"A quiet sweep cost ${best['sweep']:.2f} at {k(best)} tokens and ${last['sweep']:.2f} at {k(last)}. "
                  f"{idle} wakes this week found nothing to do.",
           "catch": "At most this much, since the thread was shorter earlier in the week. More handovers than the Sunday one.",
           "who": "factory"}


def advice(detail, health, now, app=lambda r: r.split("/")[-1]):
    """What would bring costs down, best first. Declined and finished ones are left out."""
    runs = recent(detail.get("runs", {}), now)
    month = (now - dt.timedelta(days=WINDOW_DAYS)).isoformat()
    used = {"minutes": sum(r["minutes"] for r in runs.values()),
            "credits": sum(r["credits"] for rel in detail.get("releases", {}).values() for r in rel if r["at"] > month)}
    found = [*merge_jobs(runs, app), *kit_jobs(runs), *repeats(runs), *releases(detail, now, app),
             *thread_length(health, now)]
    marks, out = health.get("advice", {}), []
    for f in found:
        mark = marks.get(f["key"], {})
        f["of"] = used.get(f["unit"])
        f["days"] = 7 if f["unit"] == "usd_list" else WINDOW_DAYS
        if mark.get("state") in ("declined", "done") or f["saves"] <= 0:
            continue
        if f["of"] and f["saves"] < f["of"] * MIN_SHARE:
            continue
        out.append({**f, "state": mark.get("state", ""), "url": mark.get("url", "")})
    return sorted(out, key=lambda f: (f["unit"] == "usd_list", -f["saves"] / (f["of"] or 1)))


# --- Limits ---------------------------------------------------------------

def next_reset(since, day):
    """The reset after `since`, clamped to the month's last day as costs.sh does."""
    y, m = divmod(since.year * 12 + since.month, 12)
    return dt.date(y, m + 1, min(day, calendar.monthrange(y, m + 1)[1]))


def outlook(detail, costs, now):
    """Per limit: this week's pace, the next reset, when it runs out, and what going over costs."""
    out, week = {}, (now - dt.timedelta(days=7)).isoformat()
    limits, since, used = costs.get("allowance") or {}, costs.get("since") or {}, costs.get("used") or {}
    pace = {"actions_minutes": sum(r["minutes"] for r in detail.get("runs", {}).values() if r["at"] > week) / 7,
            "netlify_credits": sum(r["credits"] for rel in detail.get("releases", {}).values()
                                   for r in rel if r["at"] > week) / 7}
    for what, reset in (("actions_minutes", "actions_reset_day"), ("netlify_credits", "netlify_reset_day")):
        limit = limits.get(what)
        if not limit or what not in used or not since.get(what):
            continue
        ends = next_reset(dt.date.fromisoformat(since[what]), limits.get(reset) or 1)
        row = {"pace": round(pace[what], 1), "resets": ends.isoformat(), "runs_out": None}
        if used[what] < limit and pace[what] > 0:
            out_on = now.date() + dt.timedelta(days=math.ceil((limit - used[what]) / pace[what]))
            row["runs_out"] = out_on.isoformat() if out_on < ends else None
        if what == "actions_minutes":
            row["over_usd"] = round(max(0, used[what] - limit) * MINUTE_PRICE, 2)
        out[what] = row
    return out
