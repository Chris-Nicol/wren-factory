# {{app}}: rules for building

Read `README.md` first. Its ground rules hold for every change, and the README is the current record of what this is.

<!-- states: stages ready specs release -->
## How work flows

1. **Idea.** The director raises an issue (label `stage: idea`).
2. **Defining.** The define loop asks what it needs, then writes a spec in `docs/specs/{issue}-{slug}.md` from `docs/specs/_template.md`. Label `stage: defining`. A `roadmap` issue is a parent: define splits it into build issues that link back to it, and only those get `stage: ready`.
3. **Ready.** The director agrees the spec. Label `stage: ready`, plus one size label: `small`, none for medium, or `big`.
4. **Building.** Adding `stage: ready` on an issue the director opened starts the build loop: Claude Code branches from `next` as `feat/…`. Write the tests from the spec's acceptance criteria first, then the code. Label `stage: building`.
5. **Review.** Open a PR into `next` that links the issue and the spec. CI runs. A `small` PR that passes merges itself. Anything else waits for the director. Label `stage: review`.
6. **Shipped.** The director runs the Release workflow, which fast-forwards `main` to `next`. That is the only production release. It closes the issues it ships and labels them `stage: shipped`.

The spec's size is a forecast. The gate measures every PR and labels it `size: small`, `size: medium` or `size: big` (big is over 1,000 lines or 20 files, lockfiles left out), and that measured size decides how the PR is handled. A PR that measures bigger than its spec agreed gets a comment and `{{needs}}`.

<!-- states: kit -->
## The shared factory kit

- The build loop, the small-change gate, automerge and Release come from the shared factory kit (`{{kit}}`, `docs/kit.md`), pinned to a tag. This repo keeps its own checks.
- Settings live in `.github/factory.yml`. The gate reads them from the PR's base branch.
- Moving to a new kit tag is a PR that changes only the tag.

<!-- states: branches -->
## Branches

- Never push to `main` or `next`. Every change goes through a PR into `next`.
- `main` is live. The Release workflow is the only thing that moves it.

<!-- states: small -->
## What counts as small

A PR is small only if all of these are true. The kit's gate checks them, with the limits and protected paths in `.github/factory.yml`. Keep that file and this list in step.

- It has the `small` label, set when the spec was agreed.
- The director or the build loop opened it, from a branch in this repo.
- It changes at most 5 files and 300 lines, tests included.
- It touches nothing under `.github/`, and not `CLAUDE.md`.
- It edits, renames or deletes no test that was already on `next`. The gate labels such a PR `tests changed` and it waits for the director.
- Every check passes.

If a `small` build turns out bigger than expected, say so on the issue, remove the label and carry on as a normal PR. Don't split work just to slip under the limits.

<!-- states: tests -->
## Tests

- `{{check}}`
- New behaviour gets a test, written from the spec's acceptance criteria.

<!-- states: asking -->
## Asking the director

- Ask on the issue, one comment holding every question, each with a proposed default. Label `{{needs}}` and stop until they answer.
- Record each answer in the spec's Decisions table. The spec is the source of truth, not the comment thread.

<!-- states: writing -->
## Writing

- The README, specs and docs say how things are now. No change history. Git keeps the history.
- When something ships, update the README in the same PR.
