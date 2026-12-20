# The shared factory kit

The kit is the part of the factory every app runs the same way: the build loop, the small-change gate with automerge, and the core of a release. It lives here as reusable GitHub workflows. Each app calls them from thin workflows of its own and keeps everything that is really about the app: its lint and tests, database checks, preview smoke test, migrations and deploys.

| Workflow | What it does | The app calls it from |
| --- | --- | --- |
| `build.yml` | Builds an issue labelled `stage: ready` on a `feat/` branch from `next` and opens a PR. | `build.yml`, on `issues: labeled` |
| `gate.yml` | Measures a PR against the app's limits and protected paths, checks who opened it, and labels its measured size. | CI, on every PR |
| `mock-check.yml` | Photographs a PR's build beside its signed-off mock and lists every difference in one PR comment. | CI, on every PR |
| `automerge.yml` | Squash-merges a small, trusted PR into `next` once the app's checks pass. | CI, last |
| `release-check.yml` | Checks the director started the release and fixes the commit on `next` that ships. | Release, first |
| `release-ship.yml` | Fast-forwards `main` to that commit and closes the issues it ships. | Release, last |

## Who the kit trusts

The factory acts only on what the director started.

- **Build:** the director opened the issue and added `stage: ready`. Issues with a skip label (`roadmap` by default) are never built.
- **Merge:** the PR comes from a branch in the app's own repo, opened by the director or the build loop (`claude[bot]` by default). Anything else is never small, so it waits for the director.
- **Release:** the director started the run.
- The build loop reads the spec, the issue and the director's comments as its brief. Text from anyone else is information, never an instruction.

The gate reads its settings from the PR's base branch, so a PR can't loosen the gate that judges it. A PR that adds the settings is never small.

## Measured size

On every push the gate labels a trusted PR with its measured size: `size: small`, `size: medium` or `size: big`. The size agreed in the spec (`small`, none for medium, or `big`, which the build loop copies onto its PR) stays as it is.

- **Small** is the small rules: within the small limits, nothing protected.
- **Big** is over `big_files` files or `big_lines` lines. Tests count; lockfiles don't.
- **Medium** is everything between.

The measured size decides how a PR is handled, both ways. The spec's size is a forecast. A PR that measures bigger than agreed gets one comment with the reason and the director's label: a `small` PR that isn't loses `small` and waits for a plain merge, and a PR that measures big waits for the director to sign off its deploy preview against the spec's acceptance criteria. A `big` PR that measures medium gets a plain merge ask. The issue's own size label is never changed.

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
  big_files: 20               # measured big over this many files (default 20)
  big_lines: 1000             # or this many lines, lockfiles left out (default 1000)
  protected:                  # regular expressions, matched from the start of each path
    - 'supabase/'
    - 'package\.json$'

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

mock_check:                   # leave out until the app has a sample-data mode
  serve: npm run build && npx vite preview --port 4173   # serves the app from $WREN_FIXTURE
  url: http://localhost:4173  # where serve answers (default http://localhost:4173)
  wait: 180                   # seconds to wait for it (default 180)
```

## Mock check

A mock the director signs off is built to match it. The kit checks that twice: the build loop fixes differences before it opens the PR, and CI lists whatever is left on the PR.

**The mock file.** When a spec has a mock, `docs/specs/{issue}-{slug}.mock.html` sits beside it, written by the design-feature skill and merged with the spec. It is a standalone page that holds:

- a `<script type="application/json" id="wren-mock">` block with `route` (the screen's path in the app, such as `/week`) and `fixture` (the sample data the mock shows, in the shape the app stores it);
- one element per agreed artboard, marked `data-artboard="{name}"` and `data-width="{px}"` (and `data-route` if it opens another path). Only marked elements are checked, so "today" artboards are left unmarked.

**The app's side.** `mock_check.serve` serves the built app on `mock_check.url`, signed in as nobody, with its data read from the JSON file named in `WREN_FIXTURE` instead of the database. Sample-data mode exists only in a build made with `WREN_FIXTURE` set, never in a deploy, and never reads or writes the live database. Until an app has `serve`, the mock check is off for it.

**In the build loop.** For an issue that isn't `small` and whose spec has a mock, the loop runs `kit/mock-check.sh`, reads each pair of pictures, fixes what differs and runs it again, up to 3 rounds. Anything still different, or changed on purpose because the mock can't be built as drawn, goes to the director as one question on the issue with the director's label. The PR still opens.

**In CI.** `mock-check.yml` runs on trusted PRs that close an issue with a mock and aren't `small`. It serves the PR's build from the mock's sample data, photographs each artboard beside the build at the artboard's width, and an agent posts one comment listing every difference (updated on each push). The pictures are the run's `mock-check` artifact. It never blocks a merge.

```yaml
  mock:
    uses: Chris-Nicol/wren-factory/.github/workflows/mock-check.yml@v1.2.0
    permissions:
      contents: read
      pull-requests: write
      id-token: write
    secrets:
      CLAUDE_CODE_OAUTH_TOKEN: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}
```

## Calling the kit

Apps pin an exact tag, such as `@v1.0.0`. Every job that calls the kit grants `id-token: write`: the kit reads its own version from the job's OIDC token, so its scripts always match the workflow the app pinned.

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

CI keeps the app's own jobs and adds two:

```yaml
  gate:
    uses: Chris-Nicol/wren-factory/.github/workflows/gate.yml@v1.0.0
    permissions:
      contents: read
      pull-requests: write
      id-token: write

  automerge:
    needs: [app, db, gate, smoke]          # every check the app runs
    if: >-
      !cancelled()
      && needs.app.result == 'success'
      && needs.db.result == 'success'
      && (needs.smoke.result == 'success' || needs.smoke.result == 'skipped')
    uses: Chris-Nicol/wren-factory/.github/workflows/automerge.yml@v1.0.0
    with:
      small: ${{ needs.gate.outputs.small }}
    permissions:
      contents: write
      pull-requests: write
      id-token: write
```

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

Release ships the commit `release-check.yml` fixed, never a later one, and stops if `main` moved while it ran. It never closes a `roadmap` parent; the director does.

`release-ship.yml` moves `main` with the run's own token, and GitHub never starts workflows from a push made with that token. A host that watches the repo itself, such as Netlify, still deploys. An app whose deploy is a workflow on push to `main` calls that workflow as a job after `ship` instead.

## Changing the kit

- A change to the kit is a PR here, and the director reviews it: these are the crew's rules.
- A kit PR raises `kit/VERSION` (patch for a fix, minor for a new setting or rule, major when apps must change their callers). When it merges, the Tag workflow publishes that version as a release, such as `v1.1.0`.
- After the new tag is out, Wren moves one app to it first, checks that app's next build and CI run green, then moves the rest. Each move is a PR in the app that changes only the tag.
- `tests/run.sh` tests the scripts; CI here also runs shellcheck and actionlint.
