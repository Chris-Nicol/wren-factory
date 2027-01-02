# The shared factory kit

The kit is the part of the factory every app runs the same way: the build loop, the small-change gate with automerge, and the core of a release. It lives here as reusable GitHub workflows. Each app calls them from thin workflows of its own and keeps everything that is really about the app: its lint and tests, database checks, preview smoke test, migrations and deploys.

| Workflow | What it does | The app calls it from |
| --- | --- | --- |
| `build.yml` | Builds an issue labelled `stage: ready` on a `feat/` branch from `next` and opens a PR. | `build.yml`, on `issues: labeled` |
| `gate.yml` | Measures a PR against the app's limits and protected paths, checks who opened it, and labels its measured size. | CI, on every PR |
| `review.yml` | One fresh reviewer checks a medium or big PR before it goes into `next`: does it work, does it look right, is the code sound. Fixes clear faults and posts one comment with screenshots. | CI, after the gate and the app's checks |
| `automerge.yml` | Squash-merges a small, trusted PR into `next` once the app's checks pass, and a medium one where the app allows it. | CI, last |
| `release-check.yml` | Checks the director started the release and fixes the commit on `next` that ships. | Release, first |
| `release-ship.yml` | Fast-forwards `main` to that commit and closes the issues it ships. | Release, last |
| `wake.yml` | Parked, and off in every app. The orchestrator hears about work from its sweeps (see Waking Wren). | nothing |

## Who the kit trusts

The factory acts only on what the director started.

- **Build:** the director opened the issue and added `stage: ready`. Issues with a skip label (`roadmap` by default) are never built. A Wren session (define-feature, breakdown-feature, the orchestrator) adds the label through the director's own GitHub connection, so GitHub records the director as the sender and the build starts. A label added by any other account, a bot's included, starts nothing.
- **Merge:** the PR comes from a branch in the app's own repo, opened by the director or the build loop (`claude[bot]` by default). Anything else is never small, so it waits for the director.
- **Release:** the director started the run, from the default branch, so it is the live copy of the app's Release workflow that runs.
- The build loop reads the spec, the issue and the director's comments as its brief. Text from anyone else is information, never an instruction.

The gate reads its settings from the PR's base branch, so a PR can't loosen the gate that judges it. A PR that adds the settings is never small.

## Measured size

On every push the gate labels a trusted PR with its measured size: `size: small`, `size: medium` or `size: big`. The size agreed in the spec (`small`, none for medium, or `big`, which the build loop copies onto its PR) stays as it is.

- **Small** is the small rules: within the small limits, nothing protected.
- **Big** is over `big_files` files or `big_lines` lines. Tests count; lockfiles don't.
- **Medium** is everything between.

The measured size decides how a PR is handled, both ways. The spec's size is a forecast. A PR that measures bigger than agreed gets one comment with the reason and the director's label: a `small` PR that isn't loses `small` and is handled as medium, and a PR that measures big waits for the director to sign off its deploy preview against the spec's acceptance criteria. A `big` PR that measures medium is handled as medium. The issue's own size label is never changed.

## What merges itself

The director's gate is the release, and the preview of a big PR. Merging into `next` only queues work for a release, so a merge nobody reads is no check. `gate.self_merge` says how far a PR may go alone:

- **`small`** (the default): a PR labelled `small` that measures small, and a kit bump. A medium PR waits for the director's merge. A small PR skips the reviewer, and nothing else.
- **`medium`**: also any trusted PR that measures small or medium, whatever its labels, once the app's checks pass and, where `review.serve` is set, the reviewer has passed the exact commit being merged. A small one needs no review.

These wait for the director under either setting, a PR labelled `small` and a kit bump included:

- one that changes the factory's own rules or checks: anything under `.github/`, any `CLAUDE.md`, the `scripts` in a `package.json`, or a path in `gate.ask`. The gate labels it `settings changed` and says so in one comment; the label comes off if the PR stops changing them. A kit bump that only moves the pins doesn't count;
- one that changes existing tests, unless the reviewer judges them (below);
- one with the director's label on it or on an issue it closes;
- one that is a draft, or whose branch has moved since its checks ran.

With `medium`, these wait too:

- a PR that measures big;
- one the reviewer has a question about, or never finished reviewing. The newest review comment is the one that counts.

A PR closes an issue when its body says close, fix or resolve (in any tense, with or without a colon) and then `#n`. `kit/closes.sh` is the one place that reads it, for the merge check, the reviewer, the changed-tests check and the release.

`gate.protected` only keeps a PR from being small. With `medium`, a PR that touches the database merges itself like any other, and the release message names the change before it goes live.

`automerge.yml` reads every PR again just before it merges (`kit/merge-check.sh`), and each issue it closes. What it can't read or find holds the PR and never counts as a pass. The job's summary says why. The job needs `issues: read` for that in every app.

To turn it on, set `gate.self_merge: medium`, pass the gate's `merges` and `size` to automerge, and, where the reviewer is on, add `review` to its `needs` (see Calling the kit). That PR changes `.github/`, so the director merges it.

## Changed tests

A build mustn't pass its own checks by rewriting them. On every push the gate looks for tests that were already on the base branch and that the PR edits, renames or deletes. New tests are fine. If it finds any, the PR is never small, gets the `tests changed` label and the director's label, and one comment lists the tests. It waits for the director, who checks each change is intended and merges it.

With `gate.changed_tests: reviewer` the pre-ask reviewer judges them instead, and the director hears only when it can't tie a change to the spec. It needs `gate.self_merge: medium` and `review.serve`. The PR gets no label and no comment. The reviewer runs on it even when it is small, says for each file what the test demanded, what it demands now and which line of the spec asks for that, and automerge waits for its pass. A review that leaves that out doesn't count, and neither does one whose own fixes change an old test. A PR that closes no issue has nothing to be judged against, so it still waits for the director.

Test paths come from `gate.tests`. The default covers `__tests__/`, `tests/`, `test/`, `e2e/` and `spec/` folders, and `*.test.*`, `*.spec.*` and `*_test.*` files.

## Settings: `.github/factory.yml`

Each app keeps one settings file. Its `CLAUDE.md` describes the same rules in prose for agents and points here; the workflows read only this file.

```yaml
app: My App                 # how the build loop names the app
director: your-login          # GitHub login; defaults to the repo owner
needs_label: needs-director   # the label that asks the director (default needs-director)
bots: ["claude[bot]"]         # PR authors the gate trusts besides the director

gate:
  max_files: 5                # default 5
  max_lines: 300              # default 300, tests included
  self_merge: small           # small (default) or medium: the biggest PR that may merge itself
  changed_tests: director     # director (default) or reviewer: who judges a change to an existing test
  ask:                        # with medium, extra paths that always wait for the director,
    - 'eslint\.config'        # matched from the start: put the config of your checks here
  big_files: 20               # measured big over this many files (default 20)
  big_lines: 1000             # or this many lines, lockfiles left out (default 1000)
  protected:                  # regular expressions, matched from the start of each path
    - 'supabase/'
    - 'package\.json$'
  tests:                      # regular expressions for test paths, matched anywhere (default above)
    - '(^|/)__tests__/'
    - '^supabase/tests/'

build:
  node: 22                    # set up Node when given
  node_dir: .                 # where package-lock.json lives (default .)
  deno: true                  # set up Deno (default false)
  setup: npm ci               # runs before the loop starts, so tests can run
  check: npm run lint && npm test && npm run build   # must pass before the PR
  tools: ["Bash(npm:*)", "Bash(npx:*)", "Bash(deno:*)"]  # extra tools for the loop
  skip_labels: [roadmap]      # issues with these labels are never built
  rules: |                    # extra rules, added to the end of the loop's prompt
    Never touch ios/.

review:                       # the pre-ask reviewer; leave out to keep it off
  serve: npm run build && npx vite preview --host 127.0.0.1 --port 4173 --strictPort
  url: http://127.0.0.1:4173  # where serve answers (default http://localhost:4173)
  wait: 180                   # seconds to wait for it (default 180)
  stub: http://127.0.0.1:54321  # the dead Supabase address the stubs answer for (default)
  env:                        # set while serving: point the app's Supabase address at the stub
    VITE_SUPABASE_URL: http://127.0.0.1:54321
    VITE_SUPABASE_PUBLISHABLE_KEY: stub
  types: src/integrations/supabase/types.ts   # generated database types the stubs are shaped from
  design: docs/design-system/ # the design system copy, if the app has one
```

## Mock check

A mock the director signs off is built to come out like it: the same layout, components, states and copy. Not pixel for pixel. Most drift starts in the mock, so design-feature draws it from the app's own styles file, at real scale, with only data the app holds.

**The mock file.** When a spec has a mock, `docs/specs/{issue}-{slug}.mock.html` sits beside it, written by the design-feature skill and merged with the spec. It is a standalone page built from the app's own classes, so it doubles as the markup to port. It holds:

- a `<script type="application/json" id="wren-mock">` block with `route` (the screen's path in the app, such as `/week`) and `fixture` (the sample data the mock shows, in the shape the app stores it);
- one element per agreed artboard, marked `data-artboard="{name}"` and `data-width="{px}"` (and `data-route` if it opens another path). "Today" artboards are left unmarked.

**The must-match points.** At sign-off, define-feature writes five to eight acceptance criteria marked "(mock)": the things that must hold for the build to count as the mock (layout, components, states, copy). They are tested like any other criterion. Anything else in the mock is guidance.

**In the build loop.** When the spec has a mock, the loop ports the mock's markup into the app's real components and tests the "(mock)" points. What the app can't do as drawn goes to the director as one question on the issue with the director's label. The PR still opens. The director looks at the result once, at review.

## Pre-ask reviewer

Before a PR goes into `next`, one fresh agent checks it. It is never the builder: it starts from the spec, the issue and the diff, with three hats.

- **Does it work.** Every acceptance criterion, seen on the built app. A criterion passes only on a screenshot or a captured request, never on green tests or a read of the code. What can't be seen here is marked Check on preview and goes to the director with the release, never as a question.
- **Does it look right.** On a screen change with no signed-off mock: conformance with `review.design` or, without one, the app's own tokens, components and sibling screens. Missing empty, loading, error and long-text states count. Taste is a note, never applied.
- **Is the code sound.** The diff against the spec and the app's ground rules: security, every data write, plain bugs.

**Seeing signed-in screens.** `kit/review-serve.sh` builds and serves the app with `review.env`, which points its backend (Supabase, or an app's own API and sign-in service) at `review.stub`, a dead local address. `kit/review-shoot.cjs` opens it in a browser that holds a pretend session and answers every call to it from the scenario's stubs (and a call to the app's own address, such as `/api/plan`, when a stub matches it), shaped from `review.types`. A call no stub answers fails that scenario, and the browser fetches nothing from other hosts but fonts, styles and images. Nothing changes in the app, and the reviewer never touches a deploy preview or the live database. It proves the screen, not the database behind it: that stays with the app's database tests and the director's look at the preview.

**Fixing.** Clear faults (a failing criterion, design conformance, a plain bug) are fixed on the PR's branch, with the app's `build.check` passing, at most two rounds. Its commits end with `Wren-Review: fix`. They are pushed with the run's own token, so they start no CI: the orchestrator adds a `reviewed` label to the PR, which does, and the fixed commit isn't reviewed again. It never changes a test already on `next`. What it can't settle goes on the issue as one comment with the director's label. Only a decision is a question: "please try it" never is, and nor is agreed work the build left out. The reviewer builds small gaps itself, such as a missing test. A gap that changes nothing anyone sees, does or stores is listed under Left out, and the orchestrator files it as one follow-up issue.

**Its brief.** `kit/review-issue.sh` saves the issue and the director's own comments for it, and the diff is taken from the commit the PR branched from, so a PR merged while the review runs is still reviewed whole. One merged before the review starts is skipped.

**The report.** One comment on the PR (replaced on each review), headed passed, passed after fixes, or one question first, with Works, Looks right and Code sections. Screenshots are saved to the app repo's `wren-shots` branch, one folder per PR, and shown inline.

**When it runs.** A trusted PR that closes an issue and that the gate measures medium or big. Small PRs (unless they change existing tests it judges), PRs from anyone else and apps without `review.serve` skip it, and a commit it has given a verdict on is never reviewed twice, however many times CI reruns (a label added, say). A review that didn't finish has no verdict and runs again. The gate answers the same question in its `review` output. Pass it to `review.yml` as `needed`, and a PR with nothing to review starts no job. One that couldn't start the app, or was refused a command, says so in its comment and never asks the director; the run's log lists the commands it was refused. Don't skip label events in the app: the build loop opens its PR and labels it at once, and the labelled run cancels the opened one. Because only trusted PRs reach it, the reviewer may run the app and its checks on a PR the build loop opened. The comment's second line names the verdict and the exact commit; automerge goes by that line, and only when the workflow's own account wrote it.

```yaml
  review:
    needs: [app, gate]                     # the app's checks and the gate
    if: >-
      !cancelled()
      && needs.gate.result == 'success'
      && needs.app.result == 'success'
      && needs.gate.result == 'success'
    uses: Chris-Nicol/wren-factory/.github/workflows/review.yml@v1.13.0
    with:
      size: ${{ needs.gate.outputs.size }}
      needed: ${{ needs.gate.outputs.review }}   # from v1.13.0: no job, and no minute billed, when there is nothing to review
    permissions:
      contents: write
      pull-requests: write
      issues: write
      id-token: write
    secrets:
      CLAUDE_CODE_OAUTH_TOKEN: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}
```

## Calling the kit

Apps pin an exact tag, such as `@v1.0.0`. Every job that calls the kit grants `id-token: write`: the kit reads its own version from the job's OIDC token, so its scripts always match the workflow the app pinned.

The kit's own workflows call outside actions (checkout, setup-node, the Claude Code action and the rest) by exact commit, with the version in a comment, so a moved tag can't change what runs with an app's secrets. Dependabot proposes newer commits monthly (`.github/dependabot.yml`).

Build loop:

```yaml
name: Build
on:
  issues:
    types: [labeled]
concurrency:
  group: build-${{ github.event.issue.number }}
  cancel-in-progress: false
jobs:
  build:
    uses: Chris-Nicol/wren-factory/.github/workflows/build.yml@v1.0.0
    permissions:
      contents: write
      pull-requests: write
      issues: write
      id-token: write
    secrets:
      CLAUDE_CODE_OAUTH_TOKEN: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}
```

The build opens its own PR and moves the issue to `stage: review`. `kit/finish.sh` checks that it did. If work was pushed with no PR, one short agent run opens it, with fewer tools than the build and the same token, so CI starts as usual. If there is still no PR, the build fails and names the branch: open the PR by hand rather than building again. A label left at `stage: ready` is swapped by the script.

CI keeps the app's own jobs and adds two:

```yaml
  gate:
    uses: Chris-Nicol/wren-factory/.github/workflows/gate.yml@v1.0.0
    permissions:
      contents: read
      pull-requests: write
      id-token: write

  automerge:
    needs: [app, db, gate, smoke, review]  # every check the app runs, and the reviewer if it's on
    if: >-
      !cancelled()
      && needs.app.result == 'success'
      && needs.db.result == 'success'
      && (needs.smoke.result == 'success' || needs.smoke.result == 'skipped')
    uses: Chris-Nicol/wren-factory/.github/workflows/automerge.yml@v1.0.0
    with:
      small: ${{ needs.gate.outputs.small }}
      merges: ${{ needs.gate.outputs.merges }}   # from v1.8.0, for gate.self_merge: medium
      size: ${{ needs.gate.outputs.size }}
    permissions:
      contents: write
      pull-requests: write
      issues: read                         # the last look reads the issue the PR closes
      id-token: write
```

`!cancelled()` lets a job run after one it needs has failed, so name every check that must pass, the gate included. Automerge reads the reviewer's verdict from its comment, so don't add a condition on the review job's result: a skipped or failed review holds only the PRs that needed one.

Release wraps the app's own steps:

```yaml
name: Release
on:
  workflow_dispatch:
concurrency:
  group: release
  cancel-in-progress: false
jobs:
  check:
    uses: Chris-Nicol/wren-factory/.github/workflows/release-check.yml@v1.0.0
    permissions:
      contents: read
      id-token: write
  migrate:                                 # the app's own steps, if any
    needs: check
    runs-on: ubuntu-latest
    steps:
      - run: echo "apply migrations for ${{ needs.check.outputs.head }}"
  ship:
    needs: [check, migrate]
    uses: Chris-Nicol/wren-factory/.github/workflows/release-ship.yml@v1.0.0
    with:
      base: ${{ needs.check.outputs.base }}
      head: ${{ needs.check.outputs.head }}
    permissions:
      contents: write
      issues: write
      pull-requests: read
      id-token: write
```

Release ships the commit `release-check.yml` fixed, never a later one, and stops if `main` moved while it ran. It then closes the issues it shipped, and moves each `roadmap` parent whose last child has now shipped to `stage: review`.

### When a parent closes

The director closes a parent, once they have tested it. Its roadmap item then shows Ready to test. Done closes the parent in one tap, and Test opens a thread in the app's project that closes it on their word (`skills/test-feature`). A parent in the kit's own repo is the exception: the orchestrator closes it once it has run for real and worked. The kit gets it to them: when every child of an open `roadmap` issue carries `stage: shipped`, which only a release adds, `kit/ship-parents.sh` moves the parent to `stage: review` with a comment. It never closes one. Merging into `next` isn't enough.

A child is a native sub-issue, or an issue in the same repo whose body has a line starting `Part A of #12`, `Part of #12`, `Parent: #12` or `Child of #12`. A child closed as not planned is ignored. The script leaves alone a parent with no children, one already at `stage: review`, one with a `needs-` question, and one with a sub-issue the token can't see, such as in another private repo.

Release runs the script, and so does the orchestrator's sweep, with the director's token. The sweep covers a parent whose last child ships from another repo, so link a child in another repo as a native sub-issue: a mention in its body isn't read across repos. A failure here is a warning, never a failed release.

`release-ship.yml` moves `main` with the run's own token, and GitHub never starts workflows from a push made with that token. A host that watches the repo itself, such as Netlify, still deploys. An app whose deploy is a workflow on push to `main` calls that workflow as a job after `ship` instead.

## Waking Wren

Parked: an API fire starts a fresh session that can't reach the orchestrator's thread, so every app keeps `wake.yml` disabled. The orchestrator hears about work from its sweeps, and nothing below is in use.

If it is ever turned on, the orchestrator hears about events as they happen instead of waiting for its sweep. `kit/wake.sh` picks the events that matter, from the director or the app's bots only, and `wake.yml` posts one line (repo, kind, number) to the orchestrator's scheduled task through its API trigger. Without the two secrets it does nothing, and a failed wake never fails the run.

```yaml
name: Wake Wren
on:
  issues:
    types: [labeled]
  issue_comment:
    types: [created]
  pull_request:
    types: [opened, reopened, ready_for_review]
  workflow_run:
    workflows: [Build, Release]
    types: [completed]
jobs:
  wake:
    uses: Chris-Nicol/wren-factory/.github/workflows/wake.yml@v1.6.0
    permissions:
      contents: read
      id-token: write
    secrets:
      WREN_WAKE_URL: ${{ secrets.WREN_WAKE_URL }}
      WREN_WAKE_TOKEN: ${{ secrets.WREN_WAKE_TOKEN }}
```

To set it up once, the director opens the orchestrator's scheduled task at claude.ai/code/routines, adds an API trigger, copies its fire URL and generates its token. Each app gets both as repo secrets, `WREN_WAKE_URL` and `WREN_WAKE_TOKEN`. An API fire always starts a fresh session, so the task's prompt has that session relay the line to the orchestrator's thread and stop. The token can only start that one task. Regenerating it stops the old one, so every app's secret changes with it.

## Kit bumps

Moving an app to a new kit release is a PR in the app that changes only the tag. Such a PR merges itself once the app's checks pass, even though it touches `.github/`, because the gate counts it as small when `kit/pin.sh` finds all of this:

- it changes only files under `.github/workflows/`;
- every line it changes is a `uses: <kit repo>/.github/workflows/<name>.yml@vX.Y.Z` line, and only its tag moves;
- every tag moves up, to one and the same version, and no kit workflow the app calls is left on another;
- that version is a published release of the kit (not a draft or prerelease), and it is the release judging the PR. On a PR, the app's CI runs the kit at the new tag, so the release being moved to is the one that checks the move.

The PR must still come from the director or the build loop, on a branch in the app's repo, into `next`. Anything else under `.github/`, including a new kit job or a changed input, stays protected and waits for the director. The director approves every kit change once, here, when they merge its PR.

GitHub can refuse to merge a PR that changes workflow files with the run's own token. If it does, the automerge job fails with a note saying so and the PR waits for a plain merge. The fix is one secret per app: a fine-grained token with contents, pull requests and workflows write on that repo, saved as `FACTORY_MERGE_TOKEN` and passed to automerge:

```yaml
    uses: Chris-Nicol/wren-factory/.github/workflows/automerge.yml@v1.4.0
    with:
      small: ${{ needs.gate.outputs.small }}
    secrets:
      MERGE_TOKEN: ${{ secrets.FACTORY_MERGE_TOKEN }}
```

Automerge uses it for kit bumps only; every other merge uses the run's own token.

## Changing the kit

- A change to the kit is a PR here, and the director reviews it: these are the crew's rules.
- A kit PR raises `kit/VERSION` (patch for a fix, minor for a new setting or rule, major when apps must change their callers). When it merges, the Tag workflow publishes that version as a release, such as `v1.1.0`.
- A PR that changes `skills/`, `kit/`, `templates/` or `.claude-plugin/` also raises `version` in `.claude-plugin/plugin.json`, so the plugin's Update button picks it up. CI fails the PR until it does.
- After the new tag is out, Wren opens a kit bump in one app first, the canary, and lets it merge itself. Once that app's CI on `next` and its next build run green, Wren opens the bumps in the rest, which merge themselves too. A major version changes callers, so its bumps aren't pin-only and wait for the director.
- `tests/run.sh` tests the scripts; CI here also runs shellcheck and actionlint.

## The push alarm

"Never push to `main` or `next`" can't be a GitHub rule on a private repo on GitHub Free, so every sweep checks it after the fact. It reads each repo's push history (`skills/orchestrate-factory/pushes.py`) and reports, under `PUSHED PAST THE RULES`, a change to `main` or `next` that didn't come through a PR or a Release the director started: a straight push, a force-push, a deleted branch, or a PR merged into `main` past the Release of an app that has a `next`. It uses no Actions minutes. It only tells: the push has already landed.

This repo is public, so its own `main` and the kit's `v*` tags can have real rules. They are kept as files in `protection/` (`main.json`, `kit-tags.json`) and the director imports each one under Settings, Rules, Rulesets, Import a ruleset. `main` then moves only through a PR with `kit` and `plugin-version` green, and a published tag never moves. Nobody is exempt, because agents work with the director's login. In an emergency the director sets the ruleset to Disabled on that page and turns it back on after.
