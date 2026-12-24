# Weekly critic (#16)

The pre-ask reviewer judges one PR against its spec. Nothing looks at what weeks of good PRs add up to: five ways to do the same thing, or a product that has quietly become three products. The critic does, once a week per app, and says at most three things.

## Shape

- One skill, `weekly-critic`, run weekly in each app's own Claude project, like `read-signals`. One session, two hats in turn, then a pass that tries to knock down its own findings.
- A small script, `critic.py`, does what a reader gets wrong: `pack` works out the week's facts from git, and `check` refuses a memo whose evidence isn't really in the code.
- It reads only. It never changes an app, files an issue or messages the director.

## The baseline

Drift needs something written to drift from. Each app keeps two short docs:

- `docs/principles.md`: who the app is for, its core jobs, what it isn't, and the rules its screens follow.
- `docs/patterns.md`: the one agreed way to do each thing the code does over and over.

Each is at most ten numbered rules in plain English. The critic's set-up run drafts both from the app as it is, in one PR. A doc on `next` is a signed doc, because both paths sit under `gate.ask` and the kit never merges a change to them without the director. Builds read them and follow them.

## Decisions

| Question | Answer | From |
| --- | --- | --- |
| Pre-ask review | Lives in the pre-ask reviewer (#15), not here | Agreed 20 Dec |
| What it looks for | Drift across the whole app, not faults in one PR | Agreed 20 Dec |
| Baseline | The first run drafts it, the director signs it once | Agreed 20 Dec |
| Output | At most three items. Nothing becomes an issue until the director promotes it | Agreed 20 Dec |
| Pattern seen twice | Goes to `learn-lesson` | Agreed 20 Dec |
| Who changes a signed doc | Only the director | Open, recommended |
| Where items land | The roadmap's Suggested lane, listed in the Sunday note | Open, recommended |

## Acceptance criteria

1. `critic.py pack` lists the PRs merged in the window, the files several of them touched, the files that grew most and the largest files, and stops on a shallow clone.
2. `critic.py check` refuses more than three items, a quote that isn't at the line it names, a finding seen in only one place, a PR that isn't in the history, a rule number that doesn't exist, and a key that has been raised before.
3. `check` writes the roadmap items, each with a link to every piece of evidence at the commit it was read at.
4. A week with nothing worth raising records a run and files nothing.
5. The roadmap names the weekly critic as the source of its suggestions.
6. The Sunday note says what each critic filed, or that it didn't run, and sends a cause seen in two memos to `learn-lesson`.

## Not in it

Scheduling it, writing to a live roadmap, or merging any app's baseline. Those follow the director's sign-off, one app at a time.
