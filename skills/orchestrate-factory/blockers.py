"""Works out what every queued issue is waiting for, and the step that clears it.

An issue names its blockers on a `Depends on:` line:

  Depends on: #12 in `next` and owner/other#34 released.

Older issues say it other ways ("Starts after: #12", "Needs #12 released first").
Those are read too, but marked `loose`, because the wording may hold a condition
this can't see. With no such line, GitHub's own blocked-by links are used.

Each blocker is followed down to the thing that has to move first, so an issue
two steps back names the same release as the one in front of it.
"""
import re

REF = re.compile(r"(?:https://github\.com/)?([\w.-]+/[\w.-]+)?(?:#|/issues/)(\d+)\b")
STRICT = re.compile(r"^[ \t*_>-]*depends on\b[ *_]*:?(.*)$", re.I | re.M)
LOOSE = re.compile(r"\b(?:starts? after|blocked by|waits? (?:for|on)|needs)\b[ *_]*:?((?:[^\n;.]|\.(?=\S))*)", re.I)
CLOSES = r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):? (?:{repo})?#{n}\b"

# Who has to act: the director, the orchestrator, or a build already moving.
DIRECTOR, WREN, CREW = "director", "wren", "crew"


def names(x):
    return [l["name"] for l in x.get("labels", [])]


def closes(text, repo, n):
    return re.search(CLOSES.format(repo=re.escape(repo), n=n), text or "", re.I)


def split_refs(text, repo, default):
    """[(repo, number, condition)]. In "#1, #2 in next", #1 shares #2's condition."""
    found = list(REF.finditer(text))
    out, after = [], default
    for i in reversed(range(len(found))):
        end = found[i + 1].start() if i + 1 < len(found) else len(text)
        said = text[found[i].end():end].lower()
        if re.search(r"releas|shipped|live", said):
            after = "released"
        elif "next" in said:
            after = "next"
        out.append(((found[i].group(1) or repo).lower(), int(found[i].group(2)), after))
    return out[::-1]


def parse(body, repo):
    """(blockers, loose) from an issue's text."""
    body = body or ""
    strict = [r for line in STRICT.findall(body) for r in split_refs(line, repo, "released")]
    if strict or STRICT.search(body):
        return strict, False
    # Without a condition the stricter one is assumed.
    loose = [r for line in LOOSE.findall(body) for r in split_refs(line, repo, "released")]
    return list(dict.fromkeys(loose)), bool(loose)


class Finder:
    """`facts` maps a lower-case repo to what a sweep has read of it: `name`,
    `issues` (open, by number), `prs` (open), `merged` (merged into next) and
    `releasing`. Anything else is fetched with `get`."""

    def __init__(self, facts, director, needs, get):
        self.facts, self.director, self.needs, self.get = facts, director.lower(), needs, get
        self.cache = {}

    def name(self, repo):
        return self.facts[repo]["name"] if repo in self.facts else repo

    def ref(self, repo, n, home=None):
        return f"#{n}" if repo == home else f"{self.name(repo).split('/')[-1]}#{n}"

    def issue(self, repo, n):
        open_here = self.facts.get(repo, {}).get("issues", {}).get(n)
        if open_here:
            return open_here
        if (repo, n) not in self.cache:
            self.cache[repo, n] = self.get(f"repos/{self.name(repo)}/issues/{n}")
        return self.cache[repo, n]

    def blockers(self, repo, x):
        found, loose = parse(x.get("body"), repo)
        if not found and not STRICT.search(x.get("body") or "") \
                and (x.get("issue_dependencies_summary") or {}).get("total_blocked_by"):
            linked = self.get(f"repos/{self.name(repo)}/issues/{x['number']}/dependencies/blocked_by?per_page=100")
            found = [(b["repository_url"].split("/repos/")[-1].lower(), b["number"], "released") for b in linked]
        return [b for b in found if b[:2] != (repo, x["number"])], loose

    def in_next(self, repo, n):
        f = self.facts.get(repo, {})
        return (any(closes(p, repo, n) for p in f.get("merged", []))
                and not any(closes(p["text"], repo, n) for p in f.get("prs", [])))

    def unmet(self, repo, n, condition, seen=()):
        """The steps that would clear this blocker: [(who, step, behind)]. Empty when it's met."""
        x = self.issue(repo, n)
        labels, here = names(x), self.ref(repo, n)
        if "stage: shipped" in labels:
            return []
        rebuilding = "stage: ready" in labels or "stage: building" in labels
        merged = self.in_next(repo, n) and not rebuilding
        if merged and condition == "next":
            return []
        if merged:
            product = self.name(repo).split("/")[-1]
            if self.facts[repo].get("releasing"):
                return [(CREW, f"the {product} release that is running", ())]
            return [(DIRECTOR, f"Run the {product} release", ())]
        if x["state"] == "closed":
            return [(DIRECTOR, f"{here} was closed without shipping: park what it held, or start it anyway", ())]
        pr = next((p for p in self.facts.get(repo, {}).get("prs", []) if closes(p["text"], repo, n)), None)
        if self.asks(repo) in labels:
            return [(DIRECTOR, f"Answer the question on {here}", ())]
        if pr:
            pull = f"{self.name(repo).split('/')[-1]} PR {pr['number']}"
            step = {"waiting": (DIRECTOR, f"{pr['why']}: {pull}"), "stuck": (WREN, f"{pr['why']}: {pull}")}
            return [(*step.get(pr["state"], (CREW, f"{pull} to finish its checks")), ())]
        if rebuilding:
            return [(CREW, f"{here} to be built", ())]
        if "stage: review" in labels:
            return [(DIRECTOR, f"Review and close {here}", ())]
        if (repo, n) in seen:
            return [(DIRECTOR, f"{here} waits on itself: fix its Depends on line", ())]
        deeper, loose = self.steps(repo, x, (*seen, (repo, n)))
        if deeper:
            return [(who, step, (*behind, (repo, n))) for who, step, behind in deeper]
        if self.blockers(repo, x)[0]:
            return [(WREN, f"Start {here}", ())]
        return [(DIRECTOR, f"Agree {here}, which nobody has started", ())]

    def steps(self, repo, x, seen=()):
        found, loose = self.blockers(repo, x)
        out = []
        for r, n, condition in found:
            out += self.unmet(r, n, condition, seen or ((repo, x["number"]),))
        return list(dict.fromkeys(out)), loose

    def asks(self, repo):
        """The repo's question label: its own, or the one the sweep was given."""
        return self.facts.get(repo, {}).get("needs") or self.needs

    def run(self):
        """Every open, unstarted build issue, as `blocked`, `startable` or `idle` rows."""
        blocked, startable, idle = [], [], []
        for repo, f in self.facts.items():
            for n, x in sorted(f["issues"].items()):
                labels = names(x)
                if ("stage: defining" not in labels or "roadmap" in labels or self.asks(repo) in labels
                        or x["user"]["login"].lower() != self.director
                        or any(closes(p["text"], repo, n) for p in f["prs"])):
                    continue
                row = {"repo": f["name"], "number": n, "title": x["title"], "url": x["html_url"]}
                found, loose = self.blockers(repo, x)
                steps, _ = self.steps(repo, x)
                if steps:
                    # The director's step comes first: it is the one that needs saying.
                    steps.sort(key=lambda s: (DIRECTOR, WREN, CREW).index(s[0]))
                    behind = list(dict.fromkeys(self.ref(*b, home=repo) for s in steps for b in s[2]))
                    blocked.append({**row, "who": steps[0][0], "steps": list(dict.fromkeys(s[1] for s in steps)),
                                    "behind": behind, "loose": loose})
                elif found:
                    startable.append({**row, "loose": loose,
                                      "met": [self.ref(r, m, repo) for r, m, _ in found]})
                else:
                    idle.append(row)
        return blocked, startable, idle
