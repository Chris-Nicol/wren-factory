#!/usr/bin/env python3
"""The weekly critic's facts and its evidence check. Reads git only, writes nothing to the repo.

  critic.py pack  --repo DIR --ref origin/next [--days 7] [--until ISO] [--skip REGEX]...
  critic.py check --repo DIR --ref SHA --memo memo.json --github OWNER/REPO
                  [--past items.json] [--principles PATH] [--patterns PATH] [--out items-out.json]

pack prints JSON: the PRs merged in the window, the files several of them
touched, the files that grew most, new files and the largest files.

check exits 1 and lists every fault if the memo breaks a rule, so a finding
reaches the director only with evidence that is really in the code. With --out
it writes one roadmap item per finding. --past is the roadmap's items, as a
list of objects or a map of id to object.

A memo is {"items": [...]}, at most three, each with:
  key       a short slug for this finding, the same if it is ever found again
  cause     a short slug for the kind of fault, shared across apps
  hat       "engineer" or "product"
  title     the finding in plain words
  detail    what it costs the director or a user, and the proposed fix
  rule      "principles 3" or "patterns 2", or "" when no signed rule covers it
  evidence  [{"path", "line", "quote", "note"?}], quotes copied from the code
  prs       numbers of the merged PRs that added to it
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys

MAX_ITEMS = 3
MAX_TITLE = 80
MAX_DETAIL = 400
NEAR = 2  # lines a quote may sit from the line it names
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SKIP = [r"(^|/)package-lock\.json$", r"(^|/)(yarn|pnpm-lock|deno)\.(lock|yaml)$", r"\.(png|jpe?g|gif|webp|ico|svg|woff2?|pdf)$"]
PR_SQUASH = re.compile(r"\(#(\d+)\)\s*$")
PR_MERGE = re.compile(r"^Merge pull request #(\d+) ")


class Stop(Exception):
    """A problem the caller must fix before the critic can run."""


def git(repo, *args, ok=(0,)):
    run = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, errors="replace")
    if run.returncode not in ok:
        raise Stop(f"git {args[0]} failed: {run.stderr.strip()}")
    return run.stdout


def pr_number(subject):
    found = PR_SQUASH.search(subject) or PR_MERGE.match(subject)
    return int(found.group(1)) if found else None


def merged(repo, ref, since=None, until=None):
    """Commits on the branch's own line, newest first, each with the files it changed."""
    window = [f"--since={since}"] if since else []
    window += [f"--until={until}"] if until else []
    out = git(repo, "log", "--first-parent", "-m", "--no-renames", "--numstat", "--format=%x01%H%x02%cI%x02%s%x02%b%x03", *window, ref)
    commits = []
    for block in out.split("\x01")[1:]:
        head, _, stats = block.partition("\x03")
        sha, when, subject, body = head.split("\x02")
        title = subject
        if PR_MERGE.match(subject) and body.strip():
            title = body.strip().splitlines()[0]
        files = {}
        for line in stats.strip().splitlines():
            added, removed, path = line.split("\t", 2)
            files[path] = [0 if added == "-" else int(added), 0 if removed == "-" else int(removed)]
        commits.append({"sha": sha, "merged_at": when, "pr": pr_number(subject), "title": PR_SQUASH.sub("", title).strip(), "files": files})
    return commits


def line_counts(repo, ref):
    """Lines in every text file at a commit."""
    empty = git(repo, "hash-object", "-t", "tree", "/dev/null").strip()
    counts = {}
    for line in git(repo, "diff", "--no-renames", "--numstat", empty, ref).splitlines():
        added, _, path = line.split("\t", 2)
        if added != "-":
            counts[path] = int(added)
    return counts


def pack(repo, ref, days=7, until=None, skip=()):
    if git(repo, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise Stop("This is a shallow clone, so the week's history is missing. Run git fetch --unshallow first.")
    end = dt.datetime.fromisoformat(until) if until else dt.datetime.now(dt.timezone.utc)
    if end.tzinfo is None:
        end = end.replace(tzinfo=dt.timezone.utc)
    start = end - dt.timedelta(days=days)
    ignore = re.compile("|".join([*SKIP, *skip]))
    commits = merged(repo, ref, start.isoformat(), end.isoformat())
    head = commits[0]["sha"] if commits else git(repo, "rev-list", "-1", "--first-parent", f"--until={end.isoformat()}", ref).strip()
    if not head:
        raise Stop("Nothing had been merged by then.")
    before = git(repo, "rev-list", "-1", "--first-parent", f"--until={start.isoformat()}", ref).strip()
    now = {p: n for p, n in line_counts(repo, head).items() if not ignore.search(p)}
    then = line_counts(repo, before) if before else {}

    touched = {}
    for c in commits:
        c["files"] = {p: n for p, n in c["files"].items() if not ignore.search(p)}
        for path in c["files"]:
            touched.setdefault(path, []).append(c["pr"] or c["sha"][:7])
    grew = sorted(((p, then[p], n) for p, n in now.items() if p in then and n > then[p]), key=lambda g: g[1] - g[2])
    return {
        "commit": head,
        "from": start.isoformat(),
        "to": end.isoformat(),
        "merged": [
            {"pr": c["pr"], "sha": c["sha"][:7], "merged_at": c["merged_at"], "title": c["title"], "files": len(c["files"]),
             "added": sum(a for a, _ in c["files"].values()), "removed": sum(r for _, r in c["files"].values())}
            for c in commits
        ],
        "touched_most": [{"path": p, "prs": prs} for p, prs in sorted(touched.items(), key=lambda t: (-len(t[1]), t[0])) if len(prs) >= 3 and p in now][:25],
        "grew_most": [{"path": p, "was": was, "now": n} for p, was, n in grew[:15]],
        "new_files": sorted(p for p in now if p not in then) if before else [],
        "largest": [{"path": p, "lines": n} for p, n in sorted(now.items(), key=lambda f: (-f[1], f[0]))[:15]],
    }


def squash(text):
    return " ".join(text.split())


def rules_in(repo, ref, path):
    """The numbers of a baseline doc's rules ("## 3. ..."), or None when the doc isn't on the branch."""
    if not path or not git(repo, "ls-tree", "--name-only", ref, "--", path).strip():
        return None
    return {int(n) for n in re.findall(r"^#+ (\d+)\.", git(repo, "show", f"{ref}:{path}"), re.M)}


def quote_fault(repo, ref, ev, cache):
    path, line, quote = ev.get("path"), ev.get("line"), squash(str(ev.get("quote") or ""))
    if not path or not isinstance(line, int) or line < 1 or not quote:
        return "evidence needs a path, a line number and a quote"
    if len(quote) < 8:
        return f"the quote for {path}:{line} is too short to prove anything"
    if path not in cache:
        found = git(repo, "ls-tree", "--name-only", ref, "--", path).strip() == path
        cache[path] = git(repo, "show", f"{ref}:{path}").splitlines() if found else None
    if cache[path] is None:
        return f"{path} isn't in the code at this commit"
    span = str(ev["quote"]).strip().count("\n") + 1
    near = squash("\n".join(cache[path][max(0, line - 1 - NEAR): line - 1 + span + NEAR]))
    if quote not in near:
        return f"the quote isn't at {path}:{line}"
    return None


def check(repo, ref, memo, past=(), principles=None, patterns=None):
    """Every fault in the memo, in words. An empty list means it can go to the director."""
    items = memo.get("items")
    if not isinstance(items, list):
        return ['the memo needs an "items" list']
    faults = [f"{len(items)} items: at most {MAX_ITEMS}"] if len(items) > MAX_ITEMS else []
    prs = {c["pr"] for c in merged(repo, ref)} if items else set()
    docs = {"principles": rules_in(repo, ref, principles), "patterns": rules_in(repo, ref, patterns)}
    raised = {p.get("key"): p for p in past if p.get("key")}
    seen, cache = set(), {}
    for n, item in enumerate(items, 1):
        key = str(item.get("key") or "")
        name = key or f"item {n}"
        for field in ("key", "cause"):
            if not SLUG.match(str(item.get(field) or "")):
                faults.append(f"{name}: {field} must be a short slug")
        if key in seen:
            faults.append(f"{name}: the same key twice")
        seen.add(key)
        if key in raised:
            faults.append(f"{name}: already raised, and now {raised[key].get('stage') or 'on the roadmap'}")
        if item.get("hat") not in ("engineer", "product"):
            faults.append(f'{name}: hat must be "engineer" or "product"')
        for field, limit in (("title", MAX_TITLE), ("detail", MAX_DETAIL)):
            size = len(str(item.get(field) or "").strip())
            if not size or size > limit:
                faults.append(f"{name}: {field} must be 1 to {limit} characters, not {size}")
        evidence = item.get("evidence") or []
        for ev in evidence:
            fault = quote_fault(repo, ref, ev, cache)
            if fault:
                faults.append(f"{name}: {fault}")
        if len({(ev.get("path"), ev.get("line")) for ev in evidence}) < 2:
            faults.append(f"{name}: seen in one place only, which is a fault in one PR, not drift")
        cited = set(item.get("prs") or [])
        if len(cited) < 2:
            faults.append(f"{name}: name at least two merged PRs that added to it")
        for pr in sorted(cited - prs, key=str):
            faults.append(f"{name}: #{pr} was never merged into this branch")
        rule = str(item.get("rule") or "")
        if rule:
            found = re.match(r"^(principles|patterns) (\d+)$", rule)
            if not found:
                faults.append(f'{name}: rule must read like "patterns 2"')
            elif docs[found.group(1)] is None:
                faults.append(f"{name}: {found.group(1)} isn't signed yet, so it can't be the rule broken")
            elif int(found.group(2)) not in docs[found.group(1)]:
                faults.append(f"{name}: there is no rule {rule}")
    return faults


def roadmap_items(memo, github, sha, today):
    """One Suggested roadmap item per finding, keyed by document id (see templates/roadmap/SCHEMA.md)."""
    out = {}
    for rank, item in enumerate(memo["items"], 1):
        sources = [{"label": f"{ev['path']}:{ev['line']}", "url": f"https://github.com/{github}/blob/{sha}/{ev['path']}#L{ev['line']}",
                    **({"note": ev["note"]} if ev.get("note") else {})} for ev in item["evidence"]]
        sources += [{"label": f"PR #{pr}", "url": f"https://github.com/{github}/pull/{pr}"} for pr in item["prs"]]
        out[f"critic-{item['key']}"] = {
            "title": item["title"], "detail": item["detail"], "issue": "", "stage": "Suggested", "rank": rank * 10,
            "delivery": "", "needs_chris": False, "done": False, "shipped_at": "", "source": "critic", "found_at": today,
            "key": item["key"], "cause": item["cause"], "sources": sources,
            "context": f"Hat: {item['hat']}." + (f" Breaks {item['rule']}." if item.get("rule") else " No signed rule covers it."),
        }
    return out


def past_items(path):
    if not path:
        return []
    with open(path) as f:
        data = json.load(f)
    return list(data.values()) if isinstance(data, dict) else data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("pack")
    p.add_argument("--repo", required=True)
    p.add_argument("--ref", default="origin/next")
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--until")
    p.add_argument("--skip", action="append", default=[], help="a path pattern to leave out, such as a generated file")
    c = sub.add_parser("check")
    c.add_argument("--repo", required=True)
    c.add_argument("--ref", required=True)
    c.add_argument("--memo", required=True)
    c.add_argument("--github", required=True)
    c.add_argument("--past")
    c.add_argument("--principles")
    c.add_argument("--patterns")
    c.add_argument("--out")
    args = parser.parse_args(argv)
    try:
        if args.command == "pack":
            print(json.dumps(pack(args.repo, args.ref, args.days, args.until, args.skip), indent=1))
            return 0
        with open(args.memo) as f:
            memo = json.load(f)
        faults = check(args.repo, args.ref, memo, past_items(args.past), args.principles, args.patterns)
        if faults:
            print("\n".join(faults))
            return 1
        if args.out:
            sha = git(args.repo, "rev-parse", args.ref).strip()
            with open(args.out, "w") as f:
                json.dump(roadmap_items(memo, args.github, sha, dt.date.today().isoformat()), f, indent=1)
        print(f"{len(memo['items'])} items, every quote found.")
        return 0
    except (Stop, OSError, json.JSONDecodeError) as problem:
        print(f"critic.py: {problem}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
