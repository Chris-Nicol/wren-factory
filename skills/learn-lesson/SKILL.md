---
name: learn-lesson
description: Turn something that went wrong in the Wren factory into one fix PR to a skill, the kit or a repo's CLAUDE.md, so it doesn't happen again. Use when the orchestrator records a lesson, or when the director says "learn from this" or corrects Wren.
---

# Learn lesson

The factory gets better by fixing the instructions that let a mistake through. A lesson becomes one small PR. Nothing changes until the director merges it.

## What counts as a lesson

- **A failed build.** A build loop run that still fails after its one rerun, or that the director parked.
- **A reworked PR.** A PR that took new commits after the director's review comments or a "changes requested" review.
- **A cap hit.** An idea-loop cap from define-feature or orchestrate-factory: three mock rounds without sign-off, or a second round of build questions.
- **A correction.** The director telling Wren, in a thread or on an issue, that it got something wrong.
- **A critic repeat.** The same `cause` in two weekly critic findings, in one app or across apps, leaving out any the director dismissed. The factory keeps building the same fault in.
- **Friction.** In the session that hit the lesson, repeated tool errors, denials, retries or corrections of the same kind. Count the repeats before calling anything recurring.

Record each lesson in the state file under `lessons`, newest last: date, repo, the issue or PR, the kind (from the list above), one line on what went wrong, and a short `cause` tag (such as `spec-missing-edge-case` or `mock-scale`). Leave out client data and personal details.

## Find the cause

1. Read the trail: the issue, spec, PR, review comments, CI log, or the thread where the director corrected Wren.
2. Name the instruction that should have prevented it. Ask "which line, if it had been there, would have stopped this?" The answer is a skill (`skills/`), the kit (`kit/`, `.github/workflows/`), or the app's own `CLAUDE.md`.
3. If nothing written could have prevented it (bad luck, an outside outage), note that in the lesson and stop. Not every lesson needs a PR.

## Make the fix

- **Where it goes.** A generic rule goes in the wren-factory repo, never naming an app, host or person. A rule about one app goes in that app's `CLAUDE.md`, as a PR into `next`.
- **One PR per lesson**, on a `fix/lesson-{slug}` branch: the smallest change to the instruction that would have caught it. Add the failed case to the skill as a short example ("For example, …") so the next run sees it.
- **Add an eval case.** When the fix is to grill-me, define-feature, design-studio, design-feature, design-challenge or breakdown-feature, the same PR adds the failed case to `evals/cases/` in the wren-factory repo, made up afresh so nothing real is in it (`evals/README.md`, "Add a case"). Run it against the skill before the fix, where it should fail, and after, where it should pass. If it passes before the fix, say so in the PR: the case doesn't catch the mistake yet.
- **Versions.** A wren-factory PR raises the plugin version, and the kit version too if the kit changes (CONTRIBUTING.md).
- **The PR body** gives the lesson in two lines, links the trail, quotes the line that changes, and says which lesson it closes.
- Tell the director in the orchestrator's next scored message: one line with the PR link. They merge it or close it, and either way the lesson is closed in the state file.

## Repeat brake

Before you make a fix, count lessons in the state file with the same `cause`, and hotfixes in a row on the same repo (fix PRs merged back to back for the same feature).

- At the **third lesson of the same kind**, or the **third hotfix in a row**, don't write another patch. Tell the director the pattern in one line, list the three lessons, and recommend a redesign of the part that keeps failing, filed as a `roadmap` issue on the factory roadmap. They choose: redesign it, or patch once more.

## Rules

- Never merge your own fix. Never change a skill, the kit or a CLAUDE.md outside a PR.
- One lesson, one cause, one PR. Don't bundle.
- Docs say how things are now: no history, no "updated to". British English, no em dashes.
