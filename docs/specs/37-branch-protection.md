# Branch protection (#37)

**Goal.** "Never push to `main` or `next`" becomes a wall where GitHub allows one, and an alarm where it doesn't.

## What GitHub allows

| | GitHub Free | GitHub Pro ($4 a month) |
| --- | --- | --- |
| Rules on this public repo | Yes | Yes |
| Rules on the private app repos | No: the API answers 403, "Upgrade to GitHub Pro or make this repository public" | Yes |
| Reading a private repo's push history (`/activity`) | Yes | Yes |

GitHub's "evaluate" mode, which tests a rule without enforcing it, is Enterprise only. So the dry run is ours: `protection/protect.py` compares and prints, and writes only with `--apply`.

Sources: [About rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets), [REST rules](https://docs.github.com/en/rest/repos/rules), [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches), and the API's own answers for each factory repo.

## Three parts

1. **The kit repo, on Free.** `main` takes changes only through a PR with green checks, and can't be deleted or force-pushed. Published `v*` tags can't be moved or deleted: every app runs the kit from those tags, so a moved tag would run new code in all of them.
2. **The alarm, on Free, for every factory repo.** Each sweep reads the push history of `main` and `next` and reports anything that didn't come through a PR or a Release the director started. It uses no Actions minutes. It tells the director after the fact; it stops nothing.
3. **The app repos, ready for Pro.** The same rules for `next`, and a `main` that only Release can move. The script refuses to apply them until the plan and the app's release are ready.

## Letting Release and automerge through

- **Automerge** needs no exception. It merges a PR whose checks are green, which is what the rule asks for.
- **Release** pushes to `main` with the run's own token. GitHub Actions can't be put on a bypass list in a repo owned by a person: the API answers "Actor GitHub Actions integration must be part of the ruleset source or owner organization" ([reported here](https://github.com/TMHSDigital/Blender-Developer-Tools/issues/192)). So Release earns its way in: `main` requires a `release` status set by GitHub Actions, and Release puts it on the commit just before it pushes. GitHub's docs allow a direct push once the required checks have passed.
- **Nobody is on a bypass list**, the director included. Agents work with the director's own login, so an exception for one is an exception for both. In an emergency the director switches the ruleset off in Settings, then on again.

## Acceptance criteria

1. With no flags, `protect.py` changes nothing and prints what it would do to each ruleset.
2. `--apply` creates or updates only the rulesets this folder names, then reads them back.
3. A private repo on Free gets a plain "needs GitHub Pro" and nothing is attempted.
4. A required check that didn't run on the last merged PR stops the apply, since requiring it would block every merge.
5. The app `main` rule is refused until the app's live Release can set the `release` status.
6. Release works as it does now in an app that hasn't granted `statuses: write`.
7. A direct push, force push or deletion on `main` or `next`, and a PR merged straight into an app's `main`, shows up in the next sweep with who, when and a link.
8. Merged PRs and the director's Releases never do.

## Out of scope

Signed commits, required approvals (the director is the only reviewer, and can't approve their own PRs), and undoing a flagged push.

## Not proven yet

The `release` status route follows GitHub's docs but hasn't run on a protected private repo, which needs Pro. The first app to get it is the canary: apply, run one real Release, then do the rest.

## Decisions

| Question | Answer |
| --- | --- |
| GitHub Pro? | No, the director stays on Free (22 Dec 2026). Part 3 waits. |

## Order

1. Merge the PR. It raises `kit/VERSION`, so the kit bump reaches the apps.
2. Dry-run, then apply, the kit repo's rules. The director's go-ahead.
3. The alarm starts with the plugin update.
4. Only with Pro: apply `next` in each app; add `statuses: write` to each app's `ship` job and release it; apply `main` in the canary, run a Release, then the rest.
