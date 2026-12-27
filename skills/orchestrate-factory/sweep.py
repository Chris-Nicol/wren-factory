#!/usr/bin/env python3
"""One sweep of the factory: reads every open issue and pull request in every
repo, and prints what changed since the last sweep and what is standing.

  sweep.py --state state.json --health health.json --seen sweep.json \\
           --director LOGIN [--kit OWNER/REPO] [--out now.json]

It reads all open work every time, never only what was touched lately: an issue
waiting on a release doesn't change while it waits. SEEN is this script's own
record of the last sweep, used only to mark what is new. OUT is the health
page's document, the same one `health.py snapshot` writes.

Exit code 1 means something couldn't be read; the output says what.
"""
import argparse
import base64
import re
import sys

import blockers
import health
import pushes

IDLE_HOURS = 24


def short(repo):
    return repo.split("/")[-1]


def age(since, now):
    hours = (now - health.parse(since)).total_seconds() / 3600
    return f"{hours / 24:.0f}d" if hours >= 48 else f"{hours:.0f}h" if hours >= 1 else "under 1h"


def factory_repos(director, get):
    found = get(f"search/repositories?q=user:{director}+topic:wren-factory&per_page=100")
    return [r["full_name"] for r in found["items"]]


def kit_lines(kit, repos, facts, get):
    """Apps whose pinned kit is behind the latest release."""
    latest = get(f"repos/{kit}/releases/latest")["tag_name"]
    out = []
    for repo in repos:
        try:
            f = get(f"repos/{repo}/contents/.github/workflows/build.yml?ref=next")
        except health.NotFound:
            continue
        pin = re.search(re.escape(kit) + r"/\S+@(v[\d.]+)", base64.b64decode(f["content"]).decode(), re.I)
        if pin and pin.group(1) != latest:
            bump = next((p for p in facts[repo.lower()]["prs"] if latest in p["title"]), None)
            out.append(f"Kit {latest} is out: {short(repo)} is on {pin.group(1)}"
                       + (f", bump open as PR {bump['number']}" if bump else ""))
    return out


def record(snap, facts):
    """What the next sweep compares with."""
    out = {}
    for r in snap["repos"]:
        f = facts[r["repo"].lower()]
        out[r["repo"]] = {
            "ahead": r["ahead"],
            "issues": {str(q["number"]): {"title": q["title"], "labels": sorted(blockers.names(f["issues"][q["number"]]))}
                       for q in r["queue"]},
            "prs": {str(p["number"]): {"title": p["title"], "labels": sorted(p["labels"]), "sha": p["sha"], "ci": p["ci"]}
                    for p in f["prs"]}}
    return out


def changes(old, new):
    """(lines, repos whose roadmap issues changed) between two records."""
    lines, roadmaps = [], []
    for repo, now in new.items():
        was = old.get(repo)
        if was is None:
            lines.append(f"{short(repo)}: first sweep of this repo")
            roadmaps.append(repo)
            continue
        touched = False
        for kind, word in (("issues", ""), ("prs", "PR ")):
            a, b = was[kind], now[kind]
            for n in sorted(a.keys() | b.keys(), key=int):
                x, y = a.get(n), b.get(n)
                if x == y:
                    continue
                what = []
                if x is None:
                    what.append("opened [" + ", ".join(y["labels"]) + "]")
                elif y is None:
                    what.append("no longer open")
                else:
                    gone, came = set(x["labels"]) - set(y["labels"]), set(y["labels"]) - set(x["labels"])
                    what += [f"-{l}" for l in sorted(gone)] + [f"+{l}" for l in sorted(came)]
                    if x["title"] != y["title"]:
                        what.append("renamed")
                    if x.get("sha") != y.get("sha"):
                        what.append("new commits")
                if y and "ci" in y and (x is None or x["ci"] != y["ci"]):
                    what.append(f"checks {y['ci']}")
                lines.append(f"{short(repo)} {word}#{n} {(y or x)['title']}: {', '.join(what)}")
                touched |= kind == "issues" and "roadmap" in (x or y)["labels"] + (y or x)["labels"]
        if was["ahead"] != now["ahead"]:
            lines.append(f"{short(repo)}: next is {now['ahead']} ahead of main (was {was['ahead']})")
        if touched:
            roadmaps.append(repo)
    return lines, roadmaps


def standing(snap, detail, now):
    """[(section, key, line)] for everything that needs someone, changed or not."""
    out = []
    add = lambda section, key, line: out.append((section, key, line))
    where = lambda x: f"{short(x['repo'])} #{x['number']}" if x["number"] else short(x["repo"])

    for x in detail["startable"]:
        note = " Its blocker line isn't a `Depends on:` line, so read it before starting." if x["loose"] else ""
        add("YOURS", f"start {where(x)}", f"Start {where(x)} {x['title']}: {', '.join(x['met'])} met.{note}")

    groups = {}
    for b in detail["blocked"]:
        groups.setdefault((b["who"], tuple(b["steps"])), []).append(b)
    for (who, steps), rows in groups.items():
        held = "; ".join(f"{where(b)} {b['title']}" + (f" (behind {', '.join(b['behind'])})" if b["behind"] else "")
                         for b in rows)
        section = "BLOCKED ON THE DIRECTOR" if who == blockers.DIRECTOR else "QUEUED, NOTHING TO ASK"
        key = f"blocked {steps} " + " ".join(where(b) for b in rows)
        add(section, key, f"{' + '.join(steps)}. Clears: {held}")

    blocked = {(b["repo"], b["number"]) for b in detail["blocked"]}
    for x in snap["stuck"]:
        if (x["repo"], x["number"]) not in blocked:
            add("STUCK", f"{where(x)} {x['why']} {x['title'] if not x['number'] else ''}",
                f"{where(x)} {x['title']}: {x['why']} ({age(x['since'], now) if x['since'] else 'just now'}) {x['url']}")

    for x in snap["waiting"]:
        parent = x["why"] == health.PARENT_REVIEW
        add("PARENTS TO REVIEW AND CLOSE" if parent else "WAITING ON THE DIRECTOR", f"{where(x)} {x['why']}",
            f"{where(x)} {x['title']}" + ("" if parent else f": {x['why']}") + f" ({age(x['since'], now)}) {x['url']}")

    queue = {(r["repo"], q["number"]): q["since"] for r in snap["repos"] for q in r["queue"]}
    for x in detail["idle"]:
        since = queue[x["repo"], x["number"]]
        if (now - health.parse(since)).total_seconds() > IDLE_HOURS * 3600:
            add("DEFINED, NEVER STARTED", f"idle {where(x)}",
                f"{where(x)} {x['title']}: no blockers, at stage: defining for {age(since, now)} {x['url']}")
    return out


SECTIONS = ["YOURS", "PUSHED PAST THE RULES", "BLOCKED ON THE DIRECTOR", "STUCK", "WAITING ON THE DIRECTOR", "PARENTS TO REVIEW AND CLOSE",
            "DEFINED, NEVER STARTED", "QUEUED, NOTHING TO ASK"]


def report(snap, detail, seen, now, yours=(), strays=()):
    """(text, the new record)."""
    new = record(snap, detail["facts"])
    old = seen.get("repos", {})
    lines, roadmaps = changes(old, new) if old else (["First sweep: everything below is new."], list(new))
    items = ([("YOURS", y, y) for y in yours] + [("PUSHED PAST THE RULES", k, l) for k, l in strays]
             + standing(snap, detail, now))
    known = seen.get("items", {})

    parents = sum(s == "PARENTS TO REVIEW AND CLOSE" for s, _, _ in items)
    # A build runs while its issue is still at `stage: ready`.
    building = sum(q["stage"] in ("ready", "building") and not q["parent"] for r in snap["repos"] for q in r["queue"])
    out = [f"{building} building · {len(snap['waiting']) - parents} waiting · {len(snap['stuck'])} stuck · "
           f"{parents} parents to review. Review cap: {sum(x['counts'] for x in snap['waiting'])}. "
           f"Last sweep: {seen.get('at', 'never')}"]
    if snap["failed"]:
        out.append(f"COULDN'T READ {', '.join(snap['failed'])}. Don't call this sweep quiet.")
    if lines:
        out += ["CHANGED"] + [f"- {l}" for l in lines]
    for section in SECTIONS:
        rows = [(k, l) for s, k, l in items if s == section]
        if rows:
            out += [section] + [f"- {'' if k in known else 'NEW '}{l}" for k, l in rows]
    if roadmaps:
        out.append("ROADMAPS TO SYNC: " + ", ".join(short(r) for r in roadmaps))
    if old and not lines and all(k in known for _, k, _ in items) and not snap["failed"]:
        out.append("Nothing new.")
    out += [l.strip() for l in health.expiring(snap)]
    # A repo that couldn't be read keeps its last record, so nothing is lost or invented.
    kept = {r: old[r] for r in snap["failed"] if r in old}
    keys = {k: known.get(k, health.iso(now)) for _, k, _ in items}
    if snap["failed"]:
        keys = {**known, **keys}
    return "\n".join(out), {"at": health.iso(now), "repos": {**kept, **new}, "items": keys}


def main():
    p = argparse.ArgumentParser()
    for name in ("state", "health", "seen", "director"):
        p.add_argument(f"--{name}", required=True)
    p.add_argument("--needs-label", default="needs-director",
                   help="the question label where a repo has no factory.yml; an app's needs_label wins")
    p.add_argument("--kit", help="the shared kit's repo, to spot apps on an old release")
    p.add_argument("--out", help="write the health page's document here")
    a = p.parse_args()
    now, get = health.now_utc(), health.gh
    trouble, topic = [], []
    try:
        topic = factory_repos(a.director, get)
    except (RuntimeError, health.NotFound) as e:
        trouble.append("the factory's repo list")
        print(e, file=sys.stderr)
    detail = {}
    snap = health.snapshot(health.load(a.state, {}), health.load(a.health, {}), a.director, a.needs_label, now, get,
                           topic, detail, health.beside(a.state, "costs.json"), health.beside(a.state, "metrics.json"))
    if a.out:
        health.save(a.out, snap)
    yours = []
    if a.kit:
        try:
            yours = kit_lines(a.kit, [r["repo"] for r in snap["repos"]], detail["facts"], get)
        except (RuntimeError, health.NotFound) as e:
            trouble.append("the kit's releases")
            print(e, file=sys.stderr)
    old, strays = health.load(a.seen, {}), []
    repos = {r.lower(): r for r in [r["repo"] for r in snap["repos"]] + ([a.kit] if a.kit else [])}
    for repo in repos.values():
        try:
            strays += pushes.stray(repo, a.director, pushes.since(old.get("at"), now), get)
        except (RuntimeError, health.NotFound) as e:
            trouble.append(f"{short(repo)}'s push history")
            print(e, file=sys.stderr)
    text, seen = report({**snap, "failed": snap["failed"] + trouble}, detail, old, now, yours, strays)
    health.save(a.seen, seen)
    print(text)
    return 1 if snap["failed"] or trouble else 0


if __name__ == "__main__":
    sys.exit(main())
