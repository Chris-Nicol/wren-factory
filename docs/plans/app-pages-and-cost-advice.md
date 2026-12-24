# Plan: a page per app, and cost advice

Two roadmap items that both change the factory health page. Neither has an issue yet.

## A page per app

The Apps tab replaces Queues. Each app has its own address (`#app-{repo name}`) and one page with everything about it: what is stuck or waiting, its queue, what shipped and how long that took, build minutes and Netlify credits by week, its dearest issues, how it is used, and its tokens and keys.

- Nothing new is asked of GitHub beyond each app's name in `factory.yml`. The figures come from the records `costs.sh` and `metrics.sh` already keep.
- Use comes from PostHog, once a day, through the connector the orchestrator has. Only counts and plain labels are kept. An app with no PostHog map has no such section.
- An app in use whose events have stopped, or never came, says so in red.

## Cost advice

The Costs tab opens with what would bring costs down, best first. Each entry gives what it would have saved on work already done, what it costs in return, and who decides.

- `costs.sh` keeps each job's length, so rounding can be measured. The first run after this ships reads the current billing period again, once, and takes a minute or two longer.
- `savings.py` holds the rules. It makes no GitHub calls and changes nothing itself.
- Savings are never forecasts. The only look ahead is when a limit runs out at this week's pace.
- Wren's own cost is a list price, not a bill, so it is never added to the rest and is listed last.
- Declined advice doesn't come back.

## What an app changes to save minutes

Short jobs that start side by side become one job, `checks`, in the app's own `ci.yml`:

- Its steps run in order, and each runs even if an earlier one failed, so one push still shows everything wrong.
- The database and function checks go before `npm ci`, so they run in the same clean checkout as before.
- `smoke`, `review` and `automerge` wait for `checks` instead of the separate jobs. The gate stays apart, because it is the kit's.
- Any branch protection that names the old jobs as required checks has to name `checks` instead, in the same step. Otherwise every pull request waits for a check that never comes.

## Looked at and left out

- **Skipping checks a change doesn't touch.** This saves more on top in an app whose checks are slow, and next to nothing in one whose checks already fit in a minute. It means deciding which files can't break which check, so it is worth its own change once the jobs are one.
- **Checks started twice on one commit**, and **the kit's quick checks as jobs of their own.** The page measures both and lists them if they pass 3% of what is used.
- **Fewer hourly sweeps.** They catch stuck work. What makes them dear is the length of the thread, which the page points at instead.

## Before this goes live

1. Merge the tabs (PR 66) first, since this builds on them.
2. Raise the plugin version when this leaves draft.
3. Republish the health page from the template, and let the next hourly sweep fill it.
