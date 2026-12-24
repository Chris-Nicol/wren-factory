# Factory health page: data contract

One Claude artefact made from `index.html` in this folder, declaring `db`. It is read-only: the orchestrator writes one document on each hourly sweep and the page redraws. How long something has waited is worked out on the page from `since`, so it stays right between sweeps.

The page has four tabs, each with its own address:

| Tab | Shows |
|---|---|
| For you (`#you`, the first) | `stuck`, then `waiting`, split into what needs an answer, merge or release and what is yours to review and close, then any monthly limit at 75% or more and any token within 31 days of expiry |
| Queues (`#queues`) | One repo at a time from `repos`, picked at the top, the busiest first |
| Crew (`#crew`) | `metrics`, and releases per repo from `costs.by_repo` |
| Costs (`#costs`) | `usage`, the rest of `costs`, and `secrets` |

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

`release` is `none`, `due`, `held` (a pull request is still open) or `housekeeping` (only workflow files, specs and docs are unreleased, so no release is needed).

## When an item starts waiting
- **Question:** when the needs label was last added.
- **Pull request to merge or sign off:** when its last check finished. Drafts, PRs that merge themselves, kit bumps and PRs from anyone the factory doesn't trust are left out.
- **Release:** the oldest unreleased commit, once no pull request is open.
- **Roadmap parent to review:** when it reached `stage: review`, unless an open pull request closes it: then the pull request is the ask. It doesn't count to the review cap.

## `factory/health.json` (in the project's shared files, never in a repo)
- `slug`, `url`, `version`: the artefact, and the `health/now` version last written.
- `secrets`: a list of `name`, `repo`, `expires` (`YYYY-MM-DD` or null), `estimate` (true when the date is worked out, not read), `note` (shown when there is no date), `told`. Names and dates only, never a value.
- `wakes`: `at`, `kind`, `acted`. `costs`: `at`, `session`, `total_usd` (that thread's running total at list price), `context` (tokens re-read on its last turn) and, when one could be read, `sweep` (the cost of one hourly sweep that found nothing). Both are kept for 35 days.
