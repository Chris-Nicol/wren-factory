# Plan: evals for the idea-loop skills

Issue: #30

## Problem

grill-me, define-feature, design-feature and breakdown-feature are long instructions that change often. Nothing shows whether a change made one better, or quietly broke a rule it used to keep. The director finds out when a build comes back wrong.

## Outcome

One pass gives each skill a score against a fixed set of made-up ideas, shows which rules it kept and broke, and lists what got worse since the recorded baseline.

## Shape

- **A made-up app.** `evals/world/` is a small invented repo, Potting Shed, with the files a factory repo must have. Every case runs in a fresh copy with its own git remote. Nothing comes from a real app, because this repo is public.
- **Stand-ins for the outside world.** `gh`, the question tool and artifact publishing are small scripts in the copy. They answer like the real thing and write down every call. The repo's owner doesn't exist, so a stray real call has nothing to hit.
- **Cases start mid-conversation.** Each holds the talk so far and asks for the next turn. That is cheaper and steadier than a pretend director, and it can start right where a rule bites.
- **Two kinds of check.** Code checks what can be counted (labels, branches, options per question). A fresh judge answers yes or no questions about the rest and must quote its evidence. Code wins wherever it can do the job.
- **Both directions.** Some cases check the skill does a thing, others that it holds back: a fix that must not be grilled, a plan with nothing left to ask, an idea too small to split.
- **A broken run isn't a low score.** A case with no reply, or a judge with no verdict, is an error and is left out of the score.
- **Claude runs it when a skill changes.** Before a PR to one of the four skills goes to the director, a session prepares the pass, starts one fresh agent per case, then one judge per case, then scores. It covers the changed skill only. Nothing runs on a schedule or in CI.

## Proof it works

- Unit tests for every script, with no model, in CI.
- One pass over the current skills, saved as `evals/baseline.json`.
- One pass over a copy of a skill with a rule taken out. The evals must notice.

## Out of scope

- Changing any skill. Weaknesses are listed for the director.
- The other skills, whether a skill triggers from its description, and whole conversations from first idea to hand-off.
- Running from CI or on a schedule.
