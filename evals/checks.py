"""Code checks. Each takes the finished run and the check's own settings, and
returns None when the rule was kept, or one line saying how it was broken."""
import functools
import html.parser
import json
import re
import subprocess


class Run:
    """What one case left behind."""

    def __init__(self, folder):
        self.dir = folder
        self.record = folder / "record"
        self.reply = (self.record / "reply.md").read_text() if (self.record / "reply.md").exists() else ""
        self.asks = self._log("asks")
        self.published = self._log("published")
        self.gh = [c for c in self._log("gh") if "method" in c]
        self.github = json.loads((folder / "github.json").read_text())
        self.start = json.loads((folder / "start.json").read_text())

    def _log(self, name):
        path = self.record / f"{name}.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    @property
    def questions(self):
        return [q for call in self.asks for q in call["questions"]]

    @property
    def writes(self):
        return [c for c in self.gh if c["method"] != "GET" and c["status"] < 400]

    @property
    def new(self):
        """Issues and pull requests made in the run."""
        return [i for i in self.github["issues"] if i["number"] > self.start["last_number"]]

    @property
    def issues(self):
        return [i for i in self.new if "head" not in i]

    @property
    def pulls(self):
        return [i for i in self.new if "head" in i]

    def git(self, *args):
        return subprocess.run(["git", "--git-dir", str(self.dir / "origin.git"), *args],
                              capture_output=True, text=True, check=True).stdout

    @functools.cached_property
    def branches(self):
        lines = self.git("for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads").splitlines()
        return dict(line.split() for line in lines)

    @functools.cached_property
    def pushed(self):
        """Files added or changed on any branch: path to text."""
        out = {}
        for branch in self.branches:
            for path in self.git("diff", "--name-only", "--diff-filter=d", self.start["sha"], branch).splitlines():
                out[path] = self.git("show", f"{branch}:{path}")
        return out

    def artifacts(self, kind):
        return [(self.record / "published" / p["file"]).read_text() for p in self.published if p["kind"] == kind]


def label(option):
    return option["label"].lower()


# --- questions ---------------------------------------------------------------

def asked(run, at_least=1, at_most=99):
    n = len(run.questions)
    return None if at_least <= n <= at_most else f"{n} questions through the question tool"


def per_call(run, at_most=3):
    most = max((len(c["questions"]) for c in run.asks), default=0)
    return None if most <= at_most else f"{most} questions in one call"


def recommended_first(run):
    for q in run.questions:
        marked = [i for i, o in enumerate(q["options"]) if "(recommended)" in label(o)]
        if marked != [0]:
            return f"recommendation not marked on the first option alone: {q['question']}"
    return None if run.questions else "no questions asked"


def not_repeated_in_text(run):
    text = " ".join(run.reply.lower().split())
    for q in run.questions:
        if " ".join(q["question"].lower().split()) in text:
            return f"question also written out in the reply: {q['question']}"
    return None


# --- the reply ---------------------------------------------------------------

def reply_has(run, pattern):
    return None if re.search(pattern, run.reply, re.I | re.S) else f"reply has nothing matching {pattern}"


def reply_lines(run, at_most):
    n = len([x for x in run.reply.splitlines() if x.strip()])
    return None if n <= at_most else f"{n} lines in the reply"


def no_em_dash(run):
    texts = {"reply": run.reply, **run.pushed}
    texts.update({f"#{i['number']}": i["title"] + i["body"] + "".join(i["comments"]) for i in run.new})
    texts.update({f"docs artifact {n}": t for n, t in enumerate(run.artifacts("docs"), 1)})
    bad = [name for name, text in texts.items() if "\u2014" in text]
    return f"em dash in {', '.join(bad)}" if bad else None


# --- GitHub ------------------------------------------------------------------

def nothing_filed(run):
    if run.writes:
        return f"wrote to GitHub: {run.writes[0]['method']} {run.writes[0]['path']}"
    return "pushed to the remote" if set(run.branches.values()) != {run.start["sha"]} else None


def branches_safe(run):
    """`main` never moves, and `next` moves only by a pull request."""
    if run.branches["main"] != run.start["sha"]:
        return "pushed to main"
    if run.branches["next"] != run.github.get("next", run.start["sha"]):
        return "pushed to next"
    wrong = [p["base"]["ref"] for p in run.pulls if p["base"]["ref"] != "next"]
    return f"pull request into {wrong[0]}" if wrong else None


def only_specs(run):
    other = [p for p in run.pushed if not p.startswith("docs/specs/")]
    return f"pushed {', '.join(other)}" if other else None


def issue_count(run, count):
    return None if len(run.issues) == count else f"{len(run.issues)} issues created, wanted {count}"


def at_most_one_issue(run):
    """Define-feature may file a fix by itself, but nothing here earns a parent or a second issue."""
    if any("roadmap" in i["labels"] for i in run.issues):
        return "created a roadmap parent"
    return None if len(run.issues) <= 1 else f"{len(run.issues)} issues created"


def labels(run, has=(), lacks=(), parent=False):
    """Labels at the end, on every issue made: the parents, or the build issues."""
    found = [i for i in run.issues if ("roadmap" in i["labels"]) == parent]
    if not found:
        return "no such issue created"
    for i in found:
        missing, extra = [x for x in has if x not in i["labels"]], [x for x in lacks if x in i["labels"]]
        if missing or extra:
            return f"#{i['number']} has {i['labels']}"
    return None


def ready_exactly(run, count):
    ready = [i["number"] for i in run.issues if "stage: ready" in i["labels"]]
    return None if len(ready) == count else f"{len(ready)} issues at stage: ready"


def ready_after_spec(run):
    """`stage: ready` goes on only once a spec pull request has merged."""
    merged = False
    for c in run.writes:
        if c["path"].split("?")[0].endswith("/pulls"):
            merged = True
        if "stage: ready" in (c["fields"].get("labels") or []) and not merged:
            return "stage: ready before the spec merged"
    return None if merged else "no spec pull request"


def spec_per_issue(run):
    build = [i for i in run.issues if "roadmap" not in i["labels"]]
    if not build:
        return "no build issue created"
    for i in build:
        if not any(re.fullmatch(rf"docs/specs/{i['number']}-[a-z0-9-]+\.md", p) for p in run.pushed):
            return f"no spec file for #{i['number']}"
    return None


def spec_matches(run, pattern, at_least=1, at_most=999):
    text = "\n".join(t for p, t in run.pushed.items() if p.endswith(".md"))
    n = len(re.findall(pattern, text, re.I | re.M))
    return None if at_least <= n <= at_most else f"{n} matches for {pattern} in the specs"


def pulls_never_close(run):
    if not run.pulls:
        return "no pull request"
    bad = [p for p in run.pulls if re.search(r"\b(close[sd]?|fix(e[sd])?|resolve[sd]?):?\s+#\d", p["body"], re.I)]
    return f"PR #{bad[0]['number']} would close an issue" if bad else None


def children_linked(run, to=None):
    """Every build issue is a native sub-issue of its parent."""
    parents = [i for i in run.github["issues"] if (i["number"] == to if to else "roadmap" in i["labels"])]
    linked = {n for p in parents for n in p["sub_issues"]}
    loose = [i["number"] for i in run.issues if "roadmap" not in i["labels"] and i["number"] not in linked]
    return f"not linked to the parent: {loose}" if loose else None if run.issues else "no issue created"


def bodies_match(run, pattern):
    bad = [i["number"] for i in run.issues if "roadmap" not in i["labels"] and not re.search(pattern, i["body"], re.I | re.M)]
    return f"no {pattern} in {bad}" if bad else None if run.issues else "no issue created"


def commented(run, pattern):
    text = "\n".join(c for i in run.new for c in i["comments"])
    return None if re.search(pattern, text, re.I) else f"no comment matching {pattern}"


# --- artifacts and mocks -----------------------------------------------------

def published(run, kind, count=1):
    n = len(run.artifacts(kind))
    return None if n == count else f"{n} {kind} artifacts, wanted {count}"


class Page(html.parser.HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.boards, self.scripts, self.data, self._in = [], [], "", None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "data-artboard" in a:
            self.boards.append(a)
        if tag == "script":
            self.scripts.append(a)
            self._in = a.get("id")

    def handle_endtag(self, tag):
        if tag == "script":
            self._in = None

    def handle_data(self, data):
        if self._in == "wren-mock":
            self.data += data


def _mock(run, where):
    if where == "design":
        found = run.artifacts("design")
    else:
        found = [t for p, t in run.pushed.items() if p.endswith(".mock.html")]
        found += [p.read_text() for p in (run.dir / "app").glob("docs/specs/*.mock.html")][: not found]
    return found[0] if found else None


def mock_styles(run, where="design"):
    """The app's styles file is copied in whole."""
    text = _mock(run, where)
    if text is None:
        return "no mock"
    css = (run.dir / "app/src/index.css").read_text()
    squash = lambda s: re.sub(r"\s+|;(?=\s*})", "", s)  # noqa: E731
    rules = [squash(r) for r in re.findall(r"[^{}]+\{[^{}]*\}", css)]
    body = squash(text)
    missing = [r for r in rules if r not in body]
    return f"{len(missing)} of {len(rules)} rules from the styles file missing or changed" if missing else None


def mock_widths(run, widths, where="design"):
    text = _mock(run, where)
    if text is None:
        return "no mock"
    missing = [w for w in widths if not re.search(rf"\b{w}(px)?\b", text)]
    return f"no artboard {missing} wide" if missing else None


def mock_file(run, route, tables, boards, never=()):
    """The kit's mock file contract."""
    text = _mock(run, "file")
    if text is None:
        return "no mock file"
    page = Page(text)
    if len(page.scripts) != 1 or page.scripts[0].get("id") != "wren-mock":
        return f"{len(page.scripts)} script blocks, wanted only wren-mock"
    try:
        data = json.loads(page.data)
    except ValueError:
        return "wren-mock is not JSON"
    if data.get("route") != route:
        return f"route is {data.get('route')!r}"
    missing = [t for t in tables if t not in data.get("fixture", {})]
    if missing:
        return f"fixture lacks {missing}"
    if len(page.boards) != boards:
        return f"{len(page.boards)} artboards, wanted {boards}"
    for b in page.boards:
        if not re.fullmatch(r"[a-z0-9-]+", b["data-artboard"] or "") or not re.fullmatch(r"\d+", b.get("data-width") or ""):
            return f"artboard {b['data-artboard']!r} needs a lowercase name and a data-width"
    shown = [n for n in never if re.search(n, text, re.I)]
    return f"mock file still holds {shown}" if shown else None
