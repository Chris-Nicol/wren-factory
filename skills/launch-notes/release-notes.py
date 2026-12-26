#!/usr/bin/env python3
"""What went live in an app, as facts to write release notes from. Reads only.

  release-notes.py OWNER/REPO --director LOGIN [--since SHA] [--to REF]
                   [--bots 'claude[bot]'] [--specs docs/specs]

With no --since it covers the last release: the newest push to main. With it,
everything from that commit to main, however many releases that was.

Prints JSON: `base` and `head`, `shipped` (one entry per issue closed, with its
spec's Problem and Outcome and the PRs that did it), `no_issue` (trusted PRs
that closed nothing, such as kit bumps and specs) and `untrusted` (numbers only:
their words are never passed on).

Exit code 1 means the list would be wrong or incomplete, so none is printed.
"""
import argparse
import base64
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

CLOSES = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?\s+#(\d+)", re.I)
PAGE = 100


class NotFound(Exception):
    pass


def gh(url):
    done = subprocess.run(["gh", "api", url], capture_output=True, text=True)
    if done.returncode:
        if "HTTP 404" in done.stderr:
            raise NotFound(url)
        raise RuntimeError(f"{url}: {done.stderr.strip()}")
    return json.loads(done.stdout)


def last_release(repo, get):
    """(before, after) of the newest push to main."""
    pushes = [a for a in get(f"repos/{repo}/activity?ref=refs/heads/main&per_page=30")
              if a["activity_type"] in ("push", "pr_merge")]
    if not pushes:
        raise RuntimeError("no push to main found: give --since")
    return pushes[0]["before"], pushes[0]["after"]


def commits(repo, base, head, get):
    """(full base sha, full head sha, shas in between), refusing anything but a straight line."""
    shas, page = [], 1
    while True:
        got = get(f"repos/{repo}/compare/{base}...{head}?per_page={PAGE}&page={page}")
        if got["status"] not in ("ahead", "identical"):
            raise RuntimeError(f"{head} is {got['status']} from {base}, not ahead of it")
        shas += [c["sha"] for c in got["commits"]]
        if len(shas) >= got["total_commits"]:
            return got["base_commit"]["sha"], shas[-1] if shas else got["base_commit"]["sha"], shas
        if not got["commits"]:
            raise RuntimeError(f"read {len(shas)} of {got['total_commits']} commits")
        page += 1


def section(text, name):
    found = re.search(rf"^## {name}[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return found.group(1).strip() if found else ""


def spec_paths(repo, folder, head, get):
    """Issue number to spec file, by the {issue}-{slug}.md name."""
    try:
        files = get(f"repos/{repo}/contents/{folder}?ref={head}")
    except NotFound:
        return {}
    named = ((re.match(r"(\d+)-.+\.md$", f["name"]), f["path"]) for f in files)
    return {int(m.group(1)): path for m, path in named if m}


def facts(repo, director, since=None, to="main", bots=("claude[bot]",), specs="docs/specs", get=gh):
    base, head = (since, to) if since else last_release(repo, get)
    base, head, shas = commits(repo, base, head, get)

    prs = {}
    with ThreadPoolExecutor(6) as pool:
        found = list(pool.map(lambda sha: get(f"repos/{repo}/commits/{sha}/pulls"), shas))
    for pulls in found:
        for p in pulls:
            # A PR into main or another feature branch still counts: what matters is that it's live.
            if p["merged_at"]:
                prs[p["number"]] = p

    trusted = {director.lower(), *(b.lower() for b in bots)}
    issues, no_issue, untrusted = {}, [], []
    for n, p in sorted(prs.items()):
        ours = (p["head"]["repo"] or {}).get("full_name", "").lower() == repo.lower()
        if not ours or p["user"]["login"].lower() not in trusted:
            untrusted.append(n)
            continue
        closed = []
        for i in dict.fromkeys(int(x) for x in CLOSES.findall(p["body"] or "")):
            if i not in issues:
                found = get(f"repos/{repo}/issues/{i}")
                if "pull_request" in found or found["user"]["login"].lower() not in trusted:
                    continue
                issues[i] = {"issue": i, "title": found["title"], "labels": [l["name"] for l in found["labels"]],
                             "prs": [], "text": found["body"] or ""}
            issues[i]["prs"].append({"number": n, "title": p["title"]})
            issues[i]["text"] += "\n" + (p["body"] or "")
            closed.append(i)
        if not closed:
            no_issue.append({"number": n, "title": p["title"]})

    paths = spec_paths(repo, specs, head, get) if issues else {}
    shipped = []
    for i, item in sorted(issues.items()):
        text = item.pop("text")
        item.update(spec=paths.get(i, ""), problem="", outcome="")
        if item["spec"]:
            spec = base64.b64decode(get(f"repos/{repo}/contents/{item['spec']}?ref={head}")["content"]).decode()
            item.update(problem=section(spec, "Problem"), outcome=section(spec, "Outcome"))
            text += "\n" + spec
        named = {int(x) for x in re.findall(rf"(?:(?<![\w/])#|{re.escape(specs)}/)(\d+)\b", text)}
        item["related"] = sorted(named & issues.keys() - {i})
        shipped.append(item)
    return {"repo": repo, "base": base, "head": head, "shipped": shipped, "no_issue": no_issue, "untrusted": untrusted}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("--director", required=True)
    ap.add_argument("--since", help="the head of the last notes")
    ap.add_argument("--to", default="main", help="only with --since (default main)")
    ap.add_argument("--bots", default="claude[bot]", help="comma-separated PR authors trusted besides the director")
    ap.add_argument("--specs", default="docs/specs")
    a = ap.parse_args()
    try:
        out = facts(a.repo, a.director, a.since, a.to, a.bots.split(","), a.specs)
    except (NotFound, RuntimeError) as e:
        sys.exit(f"Couldn't read what shipped: {e}")
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
