# A join-factory check

Issue: #8 · Size: big · Status: building

## Problem

A repo joins the factory by having a dozen things in place: a `CLAUDE.md` that states certain rules, `factory.yml`, thin workflows, a spec template, labels, a `next` branch, a topic and a secret. Nothing checks them, so a missing one shows up later as a build that never starts or a release that can't run.

## Outcome

One command says what a repo has, what it lacks and the order to fix it in. The `join-factory` skill turns the missing files into one PR and hands the director the short list of steps a PR can't do.

## How it behaves

- `skills/join-factory/join.py check --repo OWNER/NAME` reads GitHub and never writes. `--ref` checks a branch.
- `join.py write --repo OWNER/NAME --dir CLONE` writes only the missing files into a local clone, from `templates/join/`. An existing file is never overwritten; a `CLAUDE.md` that lacks some rules gets those sections added at the end.
- The skill has the agent fit those files to the repo, open one PR and list the setup steps.
- Labels, `next`, the topic and the secret are changes to the live repo, so the check prints the command for each and the director agrees before any is run.
- With no Build and Release workflow on the default branch, the PR targets the default branch and `next` is cut from it after the merge. GitHub only runs `issues` and `workflow_dispatch` workflows from the default branch, so a join PR into `next` could never release itself.
- What the check can't read (the secret, usually) it says it can't read. It never counts as a pass.

## Acceptance criteria

- [ ] Given a repo with nothing, when checked, then every file, label, the branch and the topic are listed as missing, and it exits 1.
- [ ] Given a repo with everything, when checked, then nothing is missing and it exits 0.
- [ ] Given a `CLAUDE.md` that doesn't say one of the rules, when checked, then that rule is named.
- [ ] Given a workflow that calls the kit without the permissions or inputs it needs, when checked, then the job and the gap are named.
- [ ] Given a refused read, when checked, then that item is "can't read", not missing or fine, and the exit code is 2 if nothing is missing.
- [ ] Given a clone with some files, when written, then existing files are untouched, the missing ones appear with no placeholder left, and a check of the result finds no missing file.
- [ ] Given the factory's existing repos, when checked, then what it reports is true of them.

## Out of scope

- Creating the repo, choosing its host, or its Claude project.
- Running the check on every sweep.

## Decisions

| Question | Answer | Date |
|---|---|---|
| Where it lives | A skill with a script beside it, like the sweep, because it is run by an agent and not by an app's CI | 2026-12-24 |
| Rules matched by what they say, not by heading | The existing repos word their headings differently and all work | 2026-12-24 |

## Open questions

- None.
