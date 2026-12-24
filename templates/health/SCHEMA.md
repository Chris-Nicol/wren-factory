# Factory health page: data contract

One Claude artefact made from `index.html` in this folder, declaring `db`. It is read-only: the orchestrator writes one document on each hourly sweep and the page redraws. How long something has waited is worked out on the page from `since`, so it stays right between sweeps.

The page has four tabs, each with its own address:

| Tab | Shows |
|---|---|
| For you (`#you`, the first) | `stuck`, then `waiting`, split into what needs an answer, merge or release and what is yours to review and close, then any monthly limit at 75% or more, or that runs out before it renews at this week's pace, and any token within 31 days of expiry |
| Apps (`#apps`, each app at `#app-{repo name}`) | A page per app: its `apps` entry, with its own rows from `stuck`, `waiting`, `repos`, `savings.advice` and `secrets`. Opens on the app with the longest queue. `#queues` still leads here |
| Crew (`#crew`) | `metrics`, and releases per repo from `costs.by_repo` |
| Costs (`#costs`) | `savings`, `usage`, the rest of `costs`, and `secrets` |

## `health/now` (written by `skills/orchestrate-factory/sweep.py --out`, or `health.py snapshot`)
| field | meaning |
| --- | --- |
| `generated_at` | ISO time of the sweep. Over two hours old in core hours, the page says a sweep was missed |
| `waiting` | What waits on the director, longest first: `repo`, `number` (null for a release), `title`, `url`, `why`, `since`, `counts` (true if it counts to the review cap) |
| `stuck` | The same fields, for a PR with failing checks, a PR that should have merged itself 30 minutes ago, a medium or big PR whose pre-ask review didn't finish or hasn't started 30 minutes after its checks, a Build, Release or Deploy that failed today, a ready issue with no PR after 60 minutes, or an issue blocked on a step only the director can take (`why` names the step) |
| `building` | How many issues are at `stage: building` |
| `repos` | Per repo: `queue` (open issues the director raised: `number`, `title`, `url`, `stage`, `since`, `parent`, `lane`, `needs`), `ahead` (commits on `next` not on `main`) and `release` |
| `failed` | Repos that couldn't be read this time |
| `secrets` | From health.json, with `days_left` and `warn` (31 days or less) |
| `usage` | `days`: the last seven London days, each with wakes by `kinds`, `idle` (wakes that found nothing), `cost`, and from the day's last reading `context` (tokens in the thread) and `sweep` (what one quiet sweep cost). All three are null on a day with no reading. `threads`: the last two threads' context size at first and last reading, and total |
| `metrics`, `costs` | Copied from the state file's keys of the same name, null until something writes them. Crew shows its figures once `metrics.this_week` exists, and Costs shows builds and releases once `costs.used` does |
| `apps` | Per repo: `name` (`app` in its `factory.yml`), `roadmap` (link), `released_at`, `costs`, `crew` and `usage`, each null when there is nothing to show |
| `savings` | Null until costs.json exists, then `where`, `advice` and `outlook` (see Savings) |

An `apps` entry's parts:

- `costs`: `minutes` and `credits` in the current billing periods, `weeks` (the last four, each `to`, `minutes`, `credits`), `where` (as in Savings, this repo only) and `dearest` (its three dearest issues of the last 30 days).
- `crew`: `shipped` in seven days, `shipped_before` in the seven before, `ready_to_live_hours` (the median from `stage: ready` to `stage: shipped`, over the `of` issues shipped in 30 days), `builds` and `failed` in seven days.
- `usage`: `at`, `rows` (up to 12, each `label`, `now` for the last seven days and `before` for the seven before), `note`, and `alert` (true when the note is a fault, such as no data arriving). Counts and labels only, never what anyone wrote.

`release` is `none`, `due`, `held` (a pull request is still open) or `housekeeping` (only workflow files, specs and docs are unreleased, so no release is needed).

## Savings
Worked out by `savings.py` from what is already recorded, on every snapshot.

- `where`: billed minutes of the last 30 days by `kinds` (Checks, Builds, Reviews, Releases, Other), their total `minutes`, and `ran`, how long the jobs really took. The gap is GitHub rounding every job up to a full minute.
- `advice`: one entry per change worth making, best first. `saves` is what it would have saved on work already done in the last `days`, out of `of`, in `unit`: `minutes`, `credits` or `usd_list` (Wren's own list price, not a bill, so always last). Also `key`, `repo` (null for the whole factory), `title`, `why`, `catch` (what it costs in return), `who` decides (`director` or `factory`), `state` (`drafted` or empty) and `url`. Anything that saves under 3% of what was used is left out.
- `outlook`: per limit, `pace` (a day, from the last seven), `resets`, `runs_out` (null unless that is before the reset) and, for minutes, `over_usd` (what going over the plan has cost so far).

| Advice | Found when |
|---|---|
| `merge:{repo}:{workflow}` | An app's own short jobs start side by side, so each is rounded up |
| `kit-jobs` | A shared workflow runs a quick check as a job of its own |
| `repeats` | A run was cancelled part way for another on the same commit |
| `releases:{repo}` | More than one live deploy on a day |
| `thread-length` | A quiet sweep costs at least twice the week's cheapest |

## When an item starts waiting
- **Question:** when the needs label was last added.
- **Pull request to merge or sign off:** when its last check finished. Drafts, PRs that merge themselves, kit bumps and PRs from anyone the factory doesn't trust are left out.
- **Release:** the oldest unreleased commit, once no pull request is open.
- **Roadmap parent to review:** when it reached `stage: review`, unless an open pull request closes it: then the pull request is the ask. It doesn't count to the review cap.

## `factory/health.json` (in the project's shared files, never in a repo)
- `slug`, `url`, `version`: the artefact, and the `health/now` version last written.
- `secrets`: a list of `name`, `repo`, `expires` (`YYYY-MM-DD` or null), `estimate` (true when the date is worked out, not read), `note` (shown when there is no date), `told`. Names and dates only, never a value.
- `wakes`: `at`, `kind`, `acted`. `costs`: `at`, `session`, `total_usd` (that thread's running total at list price), `context` (tokens re-read on its last turn) and, when one could be read, `sweep` (the cost of one hourly sweep that found nothing). Both are kept for 35 days.
- `app_usage`: per repo, the `usage` part above, written by `health.py usage`.
- `advice`: per advice `key`, its `state` (`drafted`, `declined`, `done` or empty), `url` and `at`, written by `health.py advice`. Declined and done ones leave the page.
