# Evals for the idea-loop skills

A fixed set of made-up ideas to run **grill-me**, **define-feature**, **design-studio**, **design-feature**, **design-challenge** and **breakdown-feature** against, so a change to one of them shows what it broke. `baseline.json` holds the last agreed pass.

## Run a pass

**When.** A PR that changes grill-me, define-feature, design-studio, design-feature, design-challenge or breakdown-feature gets a pass over that skill before it goes to the director. The session that wrote the change runs it, with the changed skill only, and puts the score and anything that got worse in the PR. Run more only when the director asks: it uses their allowance. Nothing runs on a schedule or in CI.

It takes a Claude session with this repo and sub-agents.

1. `python3 evals/evals.py prepare /tmp/evals/mine --skill grill-me` (or `--case NAME`, or neither for everything). It prints one prompt a case. Start a fresh sub-agent for each, all at once, with that prompt and nothing more. Don't tell it that it is being tested.
2. `python3 evals/evals.py judge /tmp/evals/mine` prints one prompt a judge. Do the same.
3. `python3 evals/evals.py score /tmp/evals/mine` prints each skill's score, every broken rule with its evidence, and what changed since the baseline.
4. Rerun a case that got worse with `--case NAME --repeat 3` in a new folder before calling it a regression. Agents vary: one miss may be chance, two in three is the skill.
5. Read the evidence before you believe it. If the case or the check was wrong, fix that, not the skill.
6. Once the skill change is agreed, `evals.py save /tmp/evals/mine --note "…"` updates the baseline, in the same PR as the skill.

To test a changed skill, run from its branch, or point `--skills` at another copy of `skills/`.

## What it costs

Each case is two agents, one to run and one to judge, and each uses about 90,000 to 135,000 tokens. Most of that is the session's own set-up, read again at the cached price.

| Pass | Agents | Time | At API prices, estimated |
|---|---|---|---|
| One skill | 4 to 14 | 2 to 3 minutes | $2 to $12 |
| Everything | 52 | about 5 minutes | $18 to $42 |

The range is wide because a sub-agent's exact bill isn't visible to the session that starts it. The low end has the set-up already cached, the high end pays for it in full every time. On a Claude plan it comes out of the usage allowance, not a bill.

## What a score means

A score is the share of a skill's rules that were kept. Every check counts once. It is a guard against getting worse, not a grade: at 100% it says these cases found nothing wrong, not that nothing is wrong.

- Agents run in the session's own set-up, so they see its tools and house rules. The brief tells them to ignore those.
- The judge is the same model as the agent. Its evidence is there to be checked.
- A rule written in two skills may survive being cut from one. The review cap is one of these.
- Cases run without sub-agents, so design-studio's separate drafts and design-challenge's fresh reviewer aren't tested.
- A case can't hold a photo, so design-studio's reading of the director's own sketch isn't tested.
- Whether a skill triggers, and how a whole conversation goes, aren't tested.

## What's in here

| Path | What it is |
|---|---|
| `cases/` | One file a case: the skill, the talk so far, and the checks. The director speaks last |
| `setups/`, `inputs/` | GitHub issues and agreed papers a case starts with |
| `world/` | Potting Shed, the invented app every case works in. Its `CLAUDE.world.md` becomes `CLAUDE.md` in the copy |
| `bin/` | Stand-ins for `gh`, the question tool and artifacts. They record every call |
| `checks.py` | The code checks |
| `evals.py` | Prepares, judges and scores |

`tests/evals.py` tests all of it without a model.

## Add a case

A lesson about one of these skills is the best source. Turn it into a case:

1. **Make it up.** This repo is public. Keep the shape of what went wrong and move it to Potting Shed. No real app, person, spec or number.
2. Start the talk just before the mistake, so the next turn is where it would happen.
3. Add a check for the rule that was broken. Use `code` if a script can tell, `judge` if not. A judge question is answered yes when the rule was kept, asks one thing, and can be settled from the files.
4. Add a check for the opposite mistake if there is one, such as asking when nothing is left to ask.
5. Run `evals.py lint`, then the case against the skill **before** its fix. If it passes, it isn't catching the mistake yet.
6. Run it against the fixed skill, and save.
