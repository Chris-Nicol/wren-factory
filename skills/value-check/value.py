#!/usr/bin/env python3
"""The two parts of the value check that must come out the same every week.

  value.py due --repo OWNER/REPO --items FILE --director LOGIN [--wait 14] [--today YYYY-MM-DD]
  value.py mark --days-used N [--used-lately] --app-days N [--again]
                [--not-measurable | --not-recording | --no-occasion] [--today YYYY-MM-DD]

`due` reads the roadmap's items (the file `db_list` saves with `as_file`: one
JSON object per line with `id` and `data`) and their issues on GitHub, and
prints which are due a check, over which dates, and which are still too new.
`mark` turns the counts into used, unused or unclear. Neither writes anything.

Exit code 1 from `due` means an issue couldn't be read; `failed` names it.
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

LONDON = ZoneInfo("Europe/London")
WAIT = 14        # days live before the first check, and between the two checks
WINDOW = 28      # never look further back than this
USED_DAYS = 2    # used on this many separate days is a habit, once is a try
APP_DAYS = 5     # the app must have been open this often before silence means unused


def gh(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or f"gh api {path} failed")
    return json.loads(r.stdout)


def pages(path, get):
    out, page = [], 1
    while True:
        got = get(f"{path}?per_page=100&page={page}")
        out += got
        if len(got) < 100:
            return out
        page += 1


def london(iso):
    return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(LONDON).date()


def live_since(repo, number, director, get):
    """(date the whole feature was live, the pieces that shipped), or (None, []).

    A parent stays open until the director confirms it, so its own close date
    says when they signed it off, not when they could start using it. The last
    child's release does.
    """
    issue = get(f"repos/{repo}/issues/{number}")
    if issue["user"]["login"].lower() != director.lower():
        return None, []
    children = pages(f"repos/{repo}/issues/{number}/sub_issues", get)
    if children:
        if any(c["state"] == "open" for c in children):
            return None, []
        done = [c for c in children if c.get("state_reason") != "not_planned"]
        if not done:
            return None, []
        parts = [{"title": c["title"], "url": c["html_url"], "shipped": str(london(c["closed_at"]))} for c in done]
        return max(london(c["closed_at"]) for c in done), parts
    shipped = [e["created_at"] for e in pages(f"repos/{repo}/issues/{number}/events", get)
               if e["event"] == "labeled" and e["label"]["name"] == "stage: shipped"]
    return (london(min(shipped)), []) if shipped else (None, [])


def due(items, repo, director, today, wait=WAIT, get=gh):
    out = {"due": [], "waiting": [], "failed": []}
    ours = re.compile(rf"^https://github\.com/{re.escape(repo)}/issues/(\d+)", re.I)
    for doc in items:
        x = doc["data"]
        again = x.get("value_again_at") or ""
        if x.get("stage") in ("Suggested", "Dismissed") or (x.get("value") and not again):
            continue
        if again and again > str(today):
            continue
        link = ours.match(x.get("issue") or "")
        live, parts = None, []
        if link:
            try:
                live, parts = live_since(repo, link.group(1), director, get)
            except (RuntimeError, KeyError, ValueError) as e:
                out["failed"].append({"id": doc["id"], "title": x.get("title", ""), "error": str(e)})
                continue
        elif not x.get("issue") and x.get("done") and x.get("shipped_at"):
            live = dt.date.fromisoformat(x["shipped_at"])
        if not live:
            continue
        row = {"id": doc["id"], "title": x.get("title", ""), "issue": x.get("issue") or "", "live": str(live)}
        ready = live + dt.timedelta(days=wait)
        if ready > today:
            out["waiting"].append({**row, "due_on": str(ready)})
            continue
        start = max(live, today - dt.timedelta(days=WINDOW))
        out["due"].append({**row, "from": str(start), "to": str(today), "again": bool(again), "parts": parts})
    out["due"].sort(key=lambda r: r["live"])
    out["waiting"].sort(key=lambda r: r["due_on"])
    return out


def mark(days_used, used_lately, app_days, today, again=False, blocked=None):
    """The mark, why, and when to look again ("" when this is the last look).

    `blocked` is why the counts can't be trusted: `measurable` (nothing it does
    is recorded), `recording` (the source was silent about everything, so a
    zero says nothing about the feature) or `occasion` (its moment, such as a
    month end, hasn't come round).
    """
    later = "" if again else str(today + dt.timedelta(days=WAIT))
    if blocked == "measurable":
        return {"value": "unclear", "why": "nothing it does is recorded", "again_at": ""}
    if blocked == "recording":
        return {"value": "unclear", "why": "usage wasn't being recorded", "again_at": later}
    if days_used >= USED_DAYS and used_lately:
        return {"value": "used", "why": f"used on {days_used} days, the last within a week", "again_at": ""}
    if days_used >= USED_DAYS:
        return {"value": "unclear", "why": f"used on {days_used} days, but not in the last week", "again_at": later}
    if days_used:
        return {"value": "unclear", "why": "used on one day only", "again_at": later}
    if blocked == "occasion":
        return {"value": "unclear", "why": "the moment to use it hasn't come round", "again_at": later}
    if app_days < APP_DAYS:
        return {"value": "unclear", "why": f"the app itself was only used on {app_days} days", "again_at": later}
    return {"value": "unused", "why": f"never used, on {app_days} days when the app was", "again_at": ""}


def read_items(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("due")
    d.add_argument("--repo", required=True)
    d.add_argument("--items", required=True)
    d.add_argument("--director", required=True)
    d.add_argument("--wait", type=int, default=WAIT)
    m = sub.add_parser("mark")
    m.add_argument("--days-used", type=int, required=True)
    m.add_argument("--used-lately", action="store_true")
    m.add_argument("--app-days", type=int, required=True)
    m.add_argument("--again", action="store_true")
    why = m.add_mutually_exclusive_group()
    for name in ("measurable", "recording"):
        why.add_argument(f"--not-{name}", dest="blocked", action="store_const", const=name)
    why.add_argument("--no-occasion", dest="blocked", action="store_const", const="occasion")
    for s in (d, m):
        s.add_argument("--today", type=dt.date.fromisoformat, default=dt.datetime.now(LONDON).date())
    a = p.parse_args(argv)
    if a.cmd == "due":
        out = due(read_items(a.items), a.repo, a.director, a.today, a.wait)
    else:
        out = mark(a.days_used, a.used_lately, a.app_days, a.today, a.again, a.blocked)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 1 if out.get("failed") else 0


if __name__ == "__main__":
    sys.exit(main())
