# Last night's rain on Today

## Problem

Fern waters ground that is already wet. It bites first thing in the morning, when Today lists what's due and says nothing about the rain.

## Outcome

Today says how much rain fell last night, above the watering rows.

## Mock or intent

https://claude.example/artifact/rain-mock

Must match:

1. The rain line sits between the "Today" title and the card, on both widths.
2. It is one line of `ps-row__meta` text, with no card, tag or icon round it.
3. With rain it reads "4 mm of rain last night", in whole millimetres.
4. Under 1 mm it reads "Dry last night".
5. With no reading it says "No rain reading for last night", in the same grey, not in clay.
6. The watering rows and their buttons are unchanged.

## Acceptance criteria

- [ ] Given yesterday's `rainfall_days` row holds 1 mm or more, when Today opens, then it says "{n} mm of rain last night", rounded to a whole number.
- [ ] Given yesterday's row holds less than 1 mm, when Today opens, then it says "Dry last night".
- [ ] Given there is no row for yesterday, when Today opens, then it says "No rain reading for last night".
- [ ] Given the rain can't be loaded, when Today opens, then the watering rows still show and the line says "No rain reading for last night".
- [ ] Given nothing is due, when Today opens, then the rain line still shows above "Nothing to water today."

## Out of scope

Changing what is due because of rain. A forecast. Rain on any other page.

## Data and security

No schema change. Reads the existing `rainfall_days` table, which only Fern can read. No server function changes. None of the ground rules is affected.

## Test plan

- App: the wording rule as a function beside `todayRows`, tested in `src/lib/`. The line's place on the page in a test of the Today page.

## Decisions

| Question | Answer | Date |
|---|---|---|
| What counts as last night? | Yesterday's `rainfall_days` row | 11 June 2026 |
| When is it dry? | Under 1 mm | 11 June 2026 |
| Should rain take crops off the list? | No, Fern decides | 11 June 2026 |

## Open questions

None.
