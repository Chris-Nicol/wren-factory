# Plan: a weekly value check per app (#34)

Two weeks after something ships, say once whether it gets used, on its roadmap item.

## Agreed

| Question | Answer |
| --- | --- |
| How heavy | Light: no success criteria in specs |
| Whose job | Its own weekly job, separate from the signal agent |
| Where | Each app's own Claude project. Wren only checks it ran |
| Result | The roadmap item is marked used, unused or unclear, with the evidence |

## Shape

- **`skills/value-check/SKILL.md`**: set up, the weekly run, a dry run that writes nothing, and the rules. Reads the app's PostHog map, as `read-signals` and `posthog-reports` do.
- **`skills/value-check/value.py`**: the two parts that must be the same every week. `due` works out which items have been live for two weeks. `mark` turns counts into a mark. Choosing which data shows use of a feature stays with the agent, because it needs reading.
- **Roadmap template**: `value` fields on an item, a `value_checks/` record per run, a chip and a line of evidence in the Shipped list and the ticket's panel, and the last run above the list.
- **Orchestrator**: one short section for the Sunday note. It speaks only when a check was missed or failed.

## The rules that matter

- **The clock starts when the last piece shipped.** A roadmap parent stays open until the director confirms it, which can be days after they could start using it.
- **Silence isn't "unused".** An item is unused only if its data was being recorded and the app was used on five or more days. Otherwise a broken tracker would mark everything unused.
- **Used means twice, and lately.** Two separate days, one in the last week. Once is a try.
- **Unclear gets one second look**, two weeks later, then stands. Something with nothing to measure, such as a restyle, is unclear at once with no second look.
- **Agents' own runs don't count** as the director using a feature.
- **Nothing follows from a mark.** The check never moves, closes or files anything.

## Open choices, built on the recommendation

| Choice | Built as | Other way |
| --- | --- | --- |
| When it runs | Sundays 15:00 London, before the signal agent and the Sunday note | Any weekly time, named in the app's `CLAUDE.md` |
| Unused items in the Sunday note | Left out: the note only says if a check was missed | Name each newly unused item there |
| Polish and plumbing | Marked unclear, with the reason | A fourth mark, or no mark |

## To turn it on

1. Take the PR out of draft with a plugin version bump, and merge it.
2. Republish each roadmap from the template.
3. In the app's project, say "set up the value check for {app}". It shows a dry run before it schedules anything.
