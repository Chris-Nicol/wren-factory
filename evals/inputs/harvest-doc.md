# Harvest page

## Problem

Fern can't tell which crops were worth the space, because nothing records what was picked.

## Outcome

Standing at the plot with a full basket, Fern logs each pick in a few seconds, and the same page shows this season's picks.

## Mock or intent

`harvest-design.html`: the new Harvest page (`/harvest`) at 1280 and 390, then empty, loading, an error, a failed save and a long crop name at 390.

- "Picked something" is the main thing to do on the page. Tapping it asks for the crop, then the amount, and saves.
- The x on a row removes it. "Removed. Undo" shows for ten seconds.

## Decisions

| Question | Answer | Date |
|---|---|---|
| How is an amount given? | A handful, a bowl or a basket. No weights: there are no scales at the plot | 10 June 2026 |
| Which seasons show? | Only this one | 10 June 2026 |
| Can a pick be edited? | No. Remove it and log it again | 10 June 2026 |

## Open questions

None.
