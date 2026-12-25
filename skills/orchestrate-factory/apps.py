#!/usr/bin/env python3
"""One app's page on the factory health page: what it costs, how its work is
going, how it is used, and where to find it.

Built from what the other scripts already recorded (costs.json, metrics.json,
the state file, health.json), with no GitHub calls. The queue, what waits and
what is stuck come from health.py; the page puts them together.
"""
import datetime as dt

import savings

WEEKS = 4


def short_title(detail, key):
    return (detail.get("issues", {}).get(key) or {}).get("title", "")


def costs(repo, detail, summary, now):
    """This period's figures, the last four weeks, and the dearest issues of the last 30 days."""
    mine = {k: r for k, r in detail.get("runs", {}).items() if savings.repo_of(k) == repo}
    rel = detail.get("releases", {}).get(repo, [])
    if not mine and not rel:
        return None
    weeks = []
    for i in reversed(range(WEEKS)):
        a, b = now - dt.timedelta(days=7 * (i + 1)), now - dt.timedelta(days=7 * i)
        inside = lambda r: a < savings.parse(r["at"]) <= b
        weeks.append({"to": b.date().isoformat(), "minutes": sum(r["minutes"] for r in mine.values() if inside(r)),
                      "credits": sum(r["credits"] for r in rel if inside(r))})
    recent = savings.recent(mine, now)
    by_issue = {}
    for r in recent.values():
        if r.get("issue"):
            by_issue[r["issue"]] = by_issue.get(r["issue"], 0) + r["minutes"]
    dear = sorted(by_issue.items(), key=lambda x: (-x[1], x[0]))[:3]
    period = (summary.get("by_repo") or {}).get(repo) or {}
    return {"minutes": period.get("minutes", 0), "credits": period.get("credits", 0), "weeks": weeks,
            "where": savings.where(recent),
            "dearest": [{"number": n, "title": short_title(detail, f"{repo}#{n}"), "minutes": m,
                         "url": f"https://github.com/{repo}/issues/{n}"} for n, m in dear]}


def crew(repo, metrics, now):
    """Issues shipped this week and last, and how long a typical one took."""
    mine = [i for k, i in metrics.get("issues", {}).items() if savings.repo_of(k) == repo]
    if not mine:
        return None

    def shipped(days_from, days_to):
        a, b = now - dt.timedelta(days=days_from), now - dt.timedelta(days=days_to)
        return [i for i in mine if i.get("shipped_at") and a < savings.parse(i["shipped_at"]) <= b]

    month, week = shipped(30, 0), now - dt.timedelta(days=7)
    took = [sum(v for k, v in i["hours"].items() if k != "defining" and v) for i in month]
    builds = [b for i in mine for b in i["builds"] if savings.parse(b["at"]) > week]
    return {"shipped": len(shipped(7, 0)), "shipped_before": len(shipped(14, 7)),
            "ready_to_live_hours": round(savings.median(took), 1) if took else None, "of": len(took),
            "builds": len(builds), "failed": sum(b["result"] == "failed" for b in builds)}


def page(repo, name, detail, metrics, state, health, now):
    live = detail.get("releases", {}).get(repo, [])
    return {"name": name or repo.split("/")[-1].replace("-", " ").capitalize(),
            "roadmap": (state.get("roadmaps", {}).get(repo) or {}).get("url", ""),
            "released_at": live[-1]["at"] if live else None,
            "costs": costs(repo, detail, state.get("costs") or {}, now),
            "crew": crew(repo, metrics, now),
            "usage": health.get("app_usage", {}).get(repo)}
